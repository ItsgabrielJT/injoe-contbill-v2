"""API pública de inventario para documentos (compras, facturas, notas de crédito, reversos).

Reglas:
- Todas las funciones reciben AsyncSession y hacen flush, NUNCA commit: el llamador confirma la transacción
  junto con el documento. Si algo falla, la transacción completa se revierte.
- Bodega y productos se validan por empresa_id y punto_emision_id del tenant.
- Las existencias se bloquean con FOR UPDATE en orden estable (producto_id, bodega_id) antes de tocar stock.
- Los productos con aplica_inventario = false se omiten (un documento puede tener servicios).
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventario.application.dto import ContextoTenant
from app.modules.inventario.domain.entities import (
    INTENTOS_CODIGO,
    LineaMovimiento,
    MovimientoInventario,
    TipoMovimiento,
    generar_codigo_lote,
)
from app.modules.inventario.domain.exceptions import (
    BodegaInactiva,
    BodegaNoEncontrada,
    CodigoDuplicado,
    ProductoNoEncontrado,
    StockInsuficiente,
)
from app.modules.inventario.infrastructure.persistence.repositories import (
    SqlAlchemyBodegaRepository,
    SqlAlchemyMovimientoRepository,
    SqlAlchemyProductoRepository,
)
from app.shared.application.trazabilidad import OrigenDocumento, descripcion as descripcion_trazabilidad

_TIPOS_DOCUMENTO = {"INGRESO": TipoMovimiento.INGRESO, "SALIDA": TipoMovimiento.SALIDA}
_ORIGENES_PROVEEDOR = ("COMPRA", "NOTA_VENTA_COMPRA", "NOTA_CREDITO_PROVEEDOR")
# Solo etiqueta de texto: los códigos guardados en origen_tipo no cambian.
_ETIQUETAS_ORIGEN = {
    "FACTURA": "FACTURA",
    "COMPRA": "COMPRA",
    "NOTA_VENTA_COMPRA": "NOTA DE VENTA",
    "NOTA_CREDITO_PROVEEDOR": "DEVOLUCIÓN N/C",
}


def etiqueta_comprobante(origen_tipo: str | None, origen_numero: str | None) -> str | None:
    """COMPROBANTE legible (p. ej. 'FACTURA 001-001-000000123'). None en movimientos manuales o antiguos."""
    if not origen_tipo:
        return None
    etiqueta = _ETIQUETAS_ORIGEN.get(origen_tipo, origen_tipo)
    return f"{etiqueta} {origen_numero}" if origen_numero else etiqueta


@dataclass(frozen=True)
class LineaDocumento:
    producto_id: int
    cantidad: Decimal


@dataclass(frozen=True)
class MovimientoDocumento:
    movimiento: MovimientoInventario
    descripcion: str


def _fecha(valor: date | datetime | None) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    return valor


def _etiqueta_tercero(origen_tipo: str) -> str:
    return "PROVEEDOR" if origen_tipo.upper() in _ORIGENES_PROVEEDOR else "CLIENTE"


async def _bodega_valida(session: AsyncSession, tenant: ContextoTenant, bodega_id: int):
    bodega = await SqlAlchemyBodegaRepository(session).obtener_por_id(bodega_id, tenant.empresa_id, tenant.punto_emision_id)
    if bodega is None:
        raise BodegaNoEncontrada()
    if not bodega.activo:
        raise BodegaInactiva()
    return bodega


async def _productos_con_inventario(session: AsyncSession, tenant: ContextoTenant, producto_ids: set[int]) -> dict:
    repo = SqlAlchemyProductoRepository(session)
    productos = {}
    for producto_id in sorted(producto_ids):
        producto = await repo.obtener_por_id(producto_id, tenant.empresa_id, tenant.punto_emision_id)
        if producto is None:
            raise ProductoNoEncontrado()
        if producto.aplica_inventario:
            productos[producto_id] = producto
    return productos


def _agrupar(lineas: list[LineaDocumento], con_inventario: set[int]) -> dict[int, Decimal]:
    totales: dict[int, Decimal] = {}
    for linea in lineas:
        if linea.producto_id in con_inventario:
            totales[linea.producto_id] = totales.get(linea.producto_id, Decimal("0")) + Decimal(linea.cantidad)
    return totales


async def _codigo_unico(repo: SqlAlchemyMovimientoRepository, tenant: ContextoTenant) -> str:
    # Cada movimiento se hace flush antes del siguiente, así que la consulta ve los códigos ya emitidos en la transacción.
    for _ in range(INTENTOS_CODIGO):
        codigo = generar_codigo_lote()
        if await repo.obtener_por_codigo(codigo, tenant.empresa_id, tenant.punto_emision_id) is None:
            return codigo
    raise CodigoDuplicado("No se pudo generar un código de lote único")


async def _validar_stock(
    repo: SqlAlchemyMovimientoRepository,
    requeridos: dict[tuple[int, int], Decimal],
    nombres: dict[int, str],
    bodegas: dict[int, str],
) -> None:
    disponibles = await repo.cantidades(list(requeridos))
    for (producto_id, bodega_id), requerido in sorted(requeridos.items()):
        disponible = disponibles.get((producto_id, bodega_id), Decimal("0"))
        if disponible - requerido < 0:
            raise StockInsuficiente(
                f"STOCK INSUFICIENTE DE {nombres.get(producto_id, producto_id)} EN BODEGA {bodegas.get(bodega_id, bodega_id)}: "
                f"DISPONIBLE {disponible}, REQUERIDO {requerido}"
            )


async def registrar_movimiento_documento(
    session: AsyncSession,
    tenant: ContextoTenant,
    tipo: str,
    bodega_id: int,
    lineas: list[LineaDocumento],
    origen: OrigenDocumento,
) -> MovimientoInventario | None:
    """Registra un INGRESO o SALIDA de un documento. Devuelve None si ninguna línea controla inventario.

    Lanza StockInsuficiente (409) con producto, bodega, disponible y requerido si una SALIDA dejaría stock negativo.
    """
    if tipo not in _TIPOS_DOCUMENTO:
        raise ValueError("El tipo de documento debe ser INGRESO o SALIDA")
    bodega = await _bodega_valida(session, tenant, bodega_id)
    productos = await _productos_con_inventario(session, tenant, {linea.producto_id for linea in lineas})
    totales = _agrupar(lineas, set(productos))
    if not totales:
        return None

    repo = SqlAlchemyMovimientoRepository(session)
    await repo.bloquear_existencias([(producto_id, bodega_id) for producto_id in totales])
    if _TIPOS_DOCUMENTO[tipo] == TipoMovimiento.SALIDA:
        await _validar_stock(
            repo,
            {(producto_id, bodega_id): cantidad for producto_id, cantidad in totales.items()},
            {pid: prod.nombre for pid, prod in productos.items()},
            {bodega_id: bodega.nombre},
        )

    movimiento = MovimientoInventario(
        id=None,
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        codigo=await _codigo_unico(repo, tenant),
        tipo=_TIPOS_DOCUMENTO[tipo],
        bodega_id=bodega_id,
        lineas=[
            LineaMovimiento(
                producto_id=producto_id,
                cantidad=cantidad,
                stock_origen_despues=Decimal("0"),
                producto_nombre=productos[producto_id].nombre,
            )
            for producto_id, cantidad in sorted(totales.items())
        ],
        origen_tipo=origen.tipo,
        origen_id=origen.id,
        origen_numero=origen.numero,
        origen_fecha=_fecha(origen.fecha),
        tercero_nombre=origen.tercero_nombre,
        tercero_identificacion=origen.tercero_identificacion,
        usuario_id=tenant.usuario_id,
        motivo=origen.motivo,
    )
    return await repo.registrar_sin_commit(movimiento)


async def revertir_movimientos_documento(
    session: AsyncSession,
    tenant: ContextoTenant,
    origen_tipo: str,
    origen_id: int,
    origen_reverso: OrigenDocumento,
) -> list[MovimientoInventario]:
    """Crea el movimiento inverso de cada INGRESO/SALIDA del documento que aún no tenga reverso.

    Idempotente: un movimiento ya reversado no se vuelve a reversar. Si el reverso de una SALIDA dejaría stock
    negativo, lanza StockInsuficiente antes de crear nada.
    """
    repo = SqlAlchemyMovimientoRepository(session)
    todos = await repo.listar_por_origen(tenant.empresa_id, tenant.punto_emision_id, origen_tipo, origen_id)
    reversados = {m.movimiento_reversado_id for m in todos if m.movimiento_reversado_id is not None}
    pendientes = [
        m
        for m in todos
        if m.movimiento_reversado_id is None
        and m.id not in reversados
        and m.tipo in (TipoMovimiento.INGRESO, TipoMovimiento.SALIDA)
    ]
    if not pendientes:
        return []

    await repo.bloquear_existencias([(linea.producto_id, m.bodega_id) for m in pendientes for linea in m.lineas])

    requeridos: dict[tuple[int, int], Decimal] = {}
    nombres: dict[int, str] = {}
    bodegas: dict[int, str] = {}
    for m in pendientes:
        if m.tipo != TipoMovimiento.INGRESO:
            continue  # el reverso de un INGRESO es una SALIDA: solo esas consumen stock
        for linea in m.lineas:
            clave = (linea.producto_id, m.bodega_id)
            requeridos[clave] = requeridos.get(clave, Decimal("0")) + Decimal(linea.cantidad)
            nombres[linea.producto_id] = linea.producto_nombre or str(linea.producto_id)
            bodegas[m.bodega_id] = m.bodega_nombre or str(m.bodega_id)
    if requeridos:
        await _validar_stock(repo, requeridos, nombres, bodegas)

    creados: list[MovimientoInventario] = []
    for original in pendientes:
        inverso = TipoMovimiento.SALIDA if original.tipo == TipoMovimiento.INGRESO else TipoMovimiento.INGRESO
        reverso = MovimientoInventario(
            id=None,
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            codigo=await _codigo_unico(repo, tenant),
            tipo=inverso,
            bodega_id=original.bodega_id,
            lineas=[
                LineaMovimiento(
                    producto_id=linea.producto_id,
                    cantidad=linea.cantidad,
                    stock_origen_despues=Decimal("0"),
                    producto_nombre=linea.producto_nombre,
                )
                for linea in original.lineas
            ],
            origen_tipo=origen_reverso.tipo,
            origen_id=origen_reverso.id,
            origen_numero=origen_reverso.numero,
            origen_fecha=_fecha(origen_reverso.fecha),
            tercero_nombre=origen_reverso.tercero_nombre or original.tercero_nombre,
            tercero_identificacion=origen_reverso.tercero_identificacion or original.tercero_identificacion,
            usuario_id=tenant.usuario_id,
            motivo=origen_reverso.motivo,
            movimiento_reversado_id=original.id,
        )
        creados.append(await repo.registrar_sin_commit(reverso))
    return creados


async def listar_movimientos_documento(
    session: AsyncSession,
    tenant: ContextoTenant,
    origen_tipo: str,
    origen_id: int,
) -> list[MovimientoDocumento]:
    """Movimientos del documento (originales y reversos) con líneas, fecha, usuario, motivo y descripción."""
    repo = SqlAlchemyMovimientoRepository(session)
    movimientos = await repo.listar_por_origen(tenant.empresa_id, tenant.punto_emision_id, origen_tipo, origen_id)
    resultado: list[MovimientoDocumento] = []
    etiqueta = _ETIQUETAS_ORIGEN.get(origen_tipo, origen_tipo)
    for m in movimientos:
        origen = OrigenDocumento(
            tipo=(
                f"REVERSO POR ANULACIÓN DE {etiqueta}"
                if m.movimiento_reversado_id
                else f"{m.tipo.value} POR {etiqueta}"
            ),
            id=m.origen_id,
            numero=m.origen_numero,
            fecha=m.origen_fecha or m.creado_en,
            tercero_nombre=m.tercero_nombre,
            tercero_identificacion=m.tercero_identificacion,
            usuario_id=m.usuario_id,
            motivo=m.motivo,
            etiqueta_tercero=_etiqueta_tercero(origen_tipo),
            usuario_nombre=m.usuario_nombre,
        )
        resultado.append(MovimientoDocumento(movimiento=m, descripcion=descripcion_trazabilidad(origen)))
    return resultado
