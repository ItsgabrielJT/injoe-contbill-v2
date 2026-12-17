"""Casos de uso de compras: borrador, vista previa, procesar, detalles, ingreso de stock, anulación y lecturas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from app.modules.compras.application.dto import (
    CompraEntrada,
    CompraRegistro,
    ContextoTenant,
    ItemEntrada,
    ItemRegistro,
    RetencionRegistro,
)
from app.modules.compras.application.ports.repositorios import (
    CompraRepository,
    CuentasPorPagarPort,
    CuotaCompra,
    FiltrosCompras,
    InventarioPort,
    MovimientoCompra,
    NombresCompra,
    NotasCreditoPort,
    PagosAplicadosPort,
    RelojPort,
    TipoRetencionProveedor,
)
from app.modules.compras.domain import reglas
from app.modules.compras.domain.exceptions import (
    AutorizacionInvalida,
    CompraConAbonos,
    CompraNoAnulable,
    CompraNoEditable,
    CompraNoEliminable,
    CompraNoEncontrada,
    CompraNoProcesable,
    FechaEmisionFutura,
    FechaRequerida,
    ItemNoIngresable,
    LineasInvalidas,
    MotivoRequerido,
    NumeroDuplicado,
    ReferenciaInvalida,
)
from app.shared.domain.cuotas import MENSUAL, Cuota, construir_cronograma
from app.shared.domain.dinero import redondear
from app.shared.domain.retencion import repartir_retencion

ESTADO_BORRADOR = "BORRADOR"
ESTADO_PROCESADA = "PROCESADA"
ESTADO_ANULADA = "ANULADA"


@dataclass(frozen=True)
class ProcesarEntrada:
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    retenciones_ids: tuple[int, ...] | None = None  # None: usa las retenciones guardadas en el borrador


@dataclass(frozen=True)
class DetallesEntrada:
    notas: str | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    sustento_tributario_id: int | None = None
    retenciones_ids: tuple[int, ...] | None = None  # None: no cambia las retenciones


@dataclass
class VistaPrevia:
    registro: CompraRegistro
    retenciones: list[reglas.RetencionCalculada] = field(default_factory=list)
    cronograma: list[Cuota] = field(default_factory=list)
    retencion_cuotas: list[Decimal] = field(default_factory=list)  # misma repartición que al procesar


@dataclass
class DetalleCompra:
    registro: CompraRegistro
    nombres: NombresCompra
    cuotas: list[CuotaCompra]
    movimientos: list[MovimientoCompra]
    tiene_abonos: bool
    porcentaje: str
    puede_editar: bool
    puede_procesar: bool
    puede_ingresar_stock: bool
    puede_anular: bool
    puede_eliminar: bool
    pagos_aplicados: list = field(default_factory=list)  # PagoAplicadoCompra (PAGOS APLICADOS)
    devueltas: dict[int, Decimal] = field(default_factory=dict)  # compra_item_id -> cantidad en NC PROCESADAS


def _texto(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpio = valor.strip().upper()
    return limpio or None


def _normalizar_items(items: list[ItemEntrada]) -> list[ItemRegistro]:
    resultado: list[ItemRegistro] = []
    for item in items:
        if (item.producto_id is None) == (item.servicio_id is None):
            raise LineasInvalidas("CADA LÍNEA DEBE SER UN PRODUCTO O UN SERVICIO")
        descripcion = _texto(item.descripcion)
        if descripcion is None:
            raise LineasInvalidas("CADA LÍNEA DEBE TENER DESCRIPCIÓN")
        if item.cantidad <= 0:
            raise LineasInvalidas("LA CANTIDAD DEBE SER MAYOR QUE CERO")
        if item.precio_unitario < 0:
            raise LineasInvalidas("EL PRECIO UNITARIO NO PUEDE SER NEGATIVO")
        if not Decimal("0") <= item.descuento_porcentaje <= Decimal("100"):
            raise LineasInvalidas("EL DESCUENTO DEBE ESTAR ENTRE 0 Y 100")
        resultado.append(
            ItemRegistro(
                id=None,
                producto_id=item.producto_id,
                servicio_id=item.servicio_id,
                bodega_id=item.bodega_id,
                codigo=_texto(item.codigo),
                descripcion=descripcion,
                cantidad=item.cantidad,
                precio_unitario=item.precio_unitario,
                descuento_porcentaje=item.descuento_porcentaje,
                tipo_impuesto=item.tipo_impuesto,
            )
        )
    return resultado


def _construir(entrada: CompraEntrada, tenant: ContextoTenant, hoy: date) -> CompraRegistro:
    """Valida y calcula todo en backend. Ignora cualquier total que venga del cliente (no existe en el contrato)."""
    numero = reglas.normalizar_numero(entrada.numero_documento)
    if entrada.fecha_emision is None:
        raise FechaRequerida()
    if entrada.fecha_emision > hoy:
        raise FechaEmisionFutura()
    items = _normalizar_items(entrada.items)
    totales = reglas.calcular_totales(
        [reglas.EntradaLinea(i.cantidad, i.precio_unitario, i.descuento_porcentaje, i.tipo_impuesto) for i in items]
    )
    for item, linea in zip(items, totales.lineas):
        item.subtotal = linea.subtotal
        item.iva_amount = linea.iva
        item.total = linea.total
    autorizacion = reglas.validar_autorizacion(entrada.numero_autorizacion) if entrada.numero_autorizacion else None
    return CompraRegistro(
        id=None,
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        usuario_id=tenant.usuario_id,
        numero_documento=numero,
        proveedor_id=entrada.proveedor_id,
        estado=ESTADO_BORRADOR,
        fecha_emision=entrada.fecha_emision,
        fecha_vencimiento=entrada.fecha_vencimiento,
        fecha_pago=entrada.fecha_pago,
        tipo_credito_id=entrada.tipo_credito_id,
        sustento_tributario_id=entrada.sustento_tributario_id,
        bodega_id=entrada.bodega_id,
        forma_pago_id=entrada.forma_pago_id,
        numero_autorizacion=autorizacion,
        fecha_autorizacion_sri=entrada.fecha_autorizacion_sri,
        subtotal_15=totales.subtotal_15,
        subtotal_5=totales.subtotal_5,
        subtotal_0=totales.subtotal_0,
        subtotal_objeto=totales.subtotal_objeto,
        subtotal_exento=totales.subtotal_exento,
        iva_15=totales.iva_15,
        iva_5=totales.iva_5,
        ice=totales.ice,
        irbpnr=totales.irbpnr,
        descuento=totales.descuento,
        total=totales.total,
        notas=_texto(entrada.notas),
        terminos=_texto(entrada.terminos),
        items=items,
    )


async def _validar_numero_libre(repo: CompraRepository, tenant: ContextoTenant, registro: CompraRegistro, excluir: int | None) -> None:
    if await repo.numero_ocupado(tenant, registro.proveedor_id, registro.numero_documento, excluir):
        raise NumeroDuplicado()


def _firma_retenciones(lineas: list[RetencionRegistro]) -> tuple:
    return tuple(sorted((r.tipo_retencion_id, r.valor_retenido) for r in lineas))


def _totales_de(registro: CompraRegistro) -> reglas.Totales:
    return reglas.Totales(
        subtotal_15=registro.subtotal_15,
        subtotal_5=registro.subtotal_5,
        subtotal_0=registro.subtotal_0,
        subtotal_objeto=registro.subtotal_objeto,
        subtotal_exento=registro.subtotal_exento,
        iva_15=registro.iva_15,
        iva_5=registro.iva_5,
    )


async def _calcular_retenciones(
    repo: CompraRepository, tenant: ContextoTenant, registro: CompraRegistro, ids: tuple[int, ...]
) -> list[reglas.RetencionCalculada]:
    """Retenciones solo si la empresa es agente. Un id ajeno, inactivo o de otro tenant rechaza la operación."""
    if not ids or not await repo.empresa_es_agente(tenant):
        return []
    tipos = await repo.tipos_retencion(tenant, list(dict.fromkeys(ids)))
    if set(tipos) != set(ids):
        raise ReferenciaInvalida("TIPO DE RETENCIÓN NO VÁLIDO O INACTIVO")
    valores = [reglas.TipoRetencionValor(i, tipos[i][0], tipos[i][1]) for i in ids]
    return reglas.calcular_retenciones(_totales_de(registro), valores)


async def _validar_retenciones_pedidas(repo: CompraRepository, tenant: ContextoTenant, ids: tuple[int, ...]) -> None:
    """Retenciones enviadas explícitamente: sin duplicados y solo si la empresa es agente de retención."""
    if not ids:
        return
    if len(set(ids)) != len(ids):
        raise ReferenciaInvalida("TIPOS DE RETENCIÓN REPETIDOS")
    if not await repo.empresa_es_agente(tenant):
        raise ReferenciaInvalida("LA EMPRESA NO ES AGENTE DE RETENCIÓN: NO SE PUEDEN REGISTRAR RETENCIONES")


def _retenciones_registro(calculadas: list[reglas.RetencionCalculada]) -> list[RetencionRegistro]:
    return [
        RetencionRegistro(
            id=None,
            tipo_retencion_id=c.tipo_retencion_id,
            base_imponible=redondear(c.base_imponible),
            porcentaje=c.porcentaje,
            valor_retenido=c.valor_retenido,
        )
        for c in calculadas
    ]


async def _cronograma_de(repo: CompraRepository, tenant: ContextoTenant, registro: CompraRegistro) -> list[Cuota]:
    cuotas, periodicidad = 1, MENSUAL
    if registro.tipo_credito_id is not None:
        datos = await repo.datos_tipo_credito(tenant, registro.tipo_credito_id)
        if datos is None:
            raise ReferenciaInvalida("TIPO DE CRÉDITO NO VÁLIDO O INACTIVO")
        cuotas, periodicidad = datos
    fecha_base = registro.fecha_pago or registro.fecha_emision
    return construir_cronograma(registro.total, cuotas, fecha_base, periodicidad)


class _CasoBase:
    def __init__(self, repo: CompraRepository, reloj: RelojPort) -> None:
        self.repo = repo
        self.reloj = reloj


class CrearBorradorCompraUseCase(_CasoBase):
    async def execute(self, entrada: CompraEntrada, tenant: ContextoTenant) -> CompraRegistro:
        await _validar_retenciones_pedidas(self.repo, tenant, entrada.retenciones_ids)
        registro = _construir(entrada, tenant, self.reloj.hoy())
        registro.creado_por = tenant.usuario_id
        registro.creado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, None)
        await self.repo.validar_referencias(tenant, registro)
        registro.retenciones = _retenciones_registro(await _calcular_retenciones(self.repo, tenant, registro, entrada.retenciones_ids))
        creado = await self.repo.insertar(registro, tenant)
        await self.repo.confirmar()
        return creado


class ActualizarBorradorCompraUseCase(_CasoBase):
    async def execute(self, compra_id: int, entrada: CompraEntrada, tenant: ContextoTenant) -> CompraRegistro:
        actual = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if actual is None:
            raise CompraNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise CompraNoEditable()
        await _validar_retenciones_pedidas(self.repo, tenant, entrada.retenciones_ids)
        registro = _construir(entrada, tenant, self.reloj.hoy())
        registro.id = compra_id
        registro.creado_por, registro.creado_en = actual.creado_por, actual.creado_en
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, compra_id)
        await self.repo.validar_referencias(tenant, registro)
        registro.retenciones = _retenciones_registro(await _calcular_retenciones(self.repo, tenant, registro, entrada.retenciones_ids))
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class EliminarBorradorCompraUseCase(_CasoBase):
    async def execute(self, compra_id: int, tenant: ContextoTenant) -> None:
        actual = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if actual is None:
            raise CompraNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise CompraNoEliminable()
        await self.repo.marcar_eliminada(compra_id, tenant)
        await self.repo.confirmar()


class ListarComprasUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosCompras, tenant: ContextoTenant):
        return await self.repo.listar(filtros, tenant)


class ListarAuditoriaUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosCompras, tenant: ContextoTenant):
        return await self.repo.auditoria(filtros, tenant)


class ExportarComprasUseCase(_CasoBase):
    """Todas las filas filtradas (sin paginar) con totales, empresa y usuario para el encabezado."""

    async def execute(self, filtros: FiltrosCompras, tenant: ContextoTenant):
        filas, _total, totales = await self.repo.listar(filtros, tenant)
        empresa = await self.repo.datos_empresa(tenant)
        usuario = await self.repo.nombre_usuario(tenant.usuario_id)
        return filas, totales, empresa, usuario


class CatalogoItemsUseCase(_CasoBase):
    async def execute(self, tenant: ContextoTenant, busqueda: str | None, proveedor_id: int | None) -> list[dict]:
        return await self.repo.catalogo_items(tenant, busqueda, proveedor_id)


class VistaPreviaCompraUseCase(_CasoBase):
    """Misma lógica que al guardar y procesar: líneas, totales, retenciones y cronograma."""

    async def execute(self, entrada: CompraEntrada, tenant: ContextoTenant) -> VistaPrevia:
        await _validar_retenciones_pedidas(self.repo, tenant, entrada.retenciones_ids)
        registro = _construir(entrada, tenant, self.reloj.hoy())
        await self.repo.validar_referencias(tenant, registro)
        retenciones = await _calcular_retenciones(self.repo, tenant, registro, entrada.retenciones_ids)
        cronograma = await _cronograma_de(self.repo, tenant, registro)
        retencion_total = sum((r.valor_retenido for r in retenciones), Decimal("0"))
        retencion_cuotas = repartir_retencion(retencion_total, [c.monto for c in cronograma])
        return VistaPrevia(
            registro=registro, retenciones=retenciones, cronograma=cronograma, retencion_cuotas=retencion_cuotas
        )


class ObtenerCompraUseCase(_CasoBase):
    """Detalle completo: cabecera, nombres, cuotas, movimientos y banderas de acción."""

    def __init__(
        self,
        repo: CompraRepository,
        reloj: RelojPort,
        cuentas: CuentasPorPagarPort,
        inventario: InventarioPort,
        pagos: PagosAplicadosPort | None = None,
        notas: NotasCreditoPort | None = None,
    ) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas
        self.inventario = inventario
        self.pagos = pagos
        self.notas = notas

    async def execute(self, compra_id: int, tenant: ContextoTenant) -> DetalleCompra:
        registro = await self.repo.obtener(compra_id, tenant)
        if registro is None:
            raise CompraNoEncontrada()
        nombres = await self.repo.nombres(tenant, registro)
        cuotas = await self.cuentas.listar_cuotas(tenant, compra_id)
        movimientos = await self.inventario.movimientos_compra(tenant, compra_id)
        abonos = await self.cuentas.tiene_abonos(tenant, compra_id)
        pendientes = [
            i for i in registro.items
            if i.producto_id is not None and nombres.producto_inventario.get(i.producto_id, False)
            and i.movimiento_inventario_id is None
        ]
        borrador = registro.estado == ESTADO_BORRADOR
        procesada = registro.estado == ESTADO_PROCESADA
        pagos_aplicados = (
            await self.pagos.de_cuotas(tenant, [c.id for c in cuotas]) if self.pagos is not None and cuotas else []
        )
        devueltas = (
            await self.notas.cantidades_devueltas(tenant, [i.id for i in registro.items if i.id is not None])
            if self.notas is not None and registro.items
            else {}
        )
        return DetalleCompra(
            registro=registro,
            nombres=nombres,
            cuotas=cuotas,
            movimientos=movimientos,
            tiene_abonos=abonos,
            porcentaje=reglas.etiqueta_tarifa([i.tipo_impuesto for i in registro.items]),
            puede_editar=borrador,
            puede_procesar=borrador,
            puede_eliminar=borrador,
            puede_ingresar_stock=procesada and bool(pendientes),
            puede_anular=procesada and not abonos,
            pagos_aplicados=pagos_aplicados,
            devueltas=devueltas,
        )


@dataclass(frozen=True)
class DefaultsProveedor:
    es_agente_retencion: bool
    direccion: str | None
    tipos_retencion: list[TipoRetencionProveedor]


class DefaultsProveedorCompraUseCase(_CasoBase):
    """Precarga al elegir proveedor: dirección y retenciones asignadas (solo si la empresa es agente)."""

    async def execute(self, tenant: ContextoTenant, proveedor_id: int) -> DefaultsProveedor:
        proveedor = await self.repo.datos_proveedor(tenant, proveedor_id)
        if proveedor is None:
            raise CompraNoEncontrada("PROVEEDOR NO ENCONTRADO")
        es_agente = await self.repo.empresa_es_agente(tenant)
        tipos = await self.repo.tipos_retencion_proveedor(tenant, proveedor_id) if es_agente else []
        return DefaultsProveedor(es_agente_retencion=es_agente, direccion=proveedor.direccion, tipos_retencion=tipos)


class ProcesarCompraUseCase(_CasoBase):
    """Transacción única: BORRADOR con bloqueo, autorización y fecha, cuotas CxP, retenciones y precios de compra."""

    def __init__(self, repo: CompraRepository, reloj: RelojPort, cuentas: CuentasPorPagarPort) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas

    async def execute(self, compra_id: int, datos: ProcesarEntrada, tenant: ContextoTenant) -> CompraRegistro:
        registro = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if registro is None:
            raise CompraNoEncontrada()
        if registro.estado != ESTADO_BORRADOR:
            raise CompraNoProcesable()
        if datos.retenciones_ids is not None:
            await _validar_retenciones_pedidas(self.repo, tenant, datos.retenciones_ids)

        autorizacion = datos.numero_autorizacion if datos.numero_autorizacion is not None else registro.numero_autorizacion
        if autorizacion is None:
            raise AutorizacionInvalida()
        registro.numero_autorizacion = reglas.validar_autorizacion(autorizacion)
        registro.fecha_autorizacion_sri = datos.fecha_autorizacion_sri or registro.fecha_autorizacion_sri
        if registro.fecha_autorizacion_sri is None:
            raise FechaRequerida("LA FECHA DE AUTORIZACIÓN SRI ES OBLIGATORIA")
        if datos.fecha_vencimiento is not None:
            registro.fecha_vencimiento = datos.fecha_vencimiento
        if datos.fecha_pago is not None:
            registro.fecha_pago = datos.fecha_pago

        await self.repo.validar_referencias(tenant, registro)
        ids = datos.retenciones_ids
        if ids is None:
            ids = tuple(r.tipo_retencion_id for r in registro.retenciones)
        registro.retenciones = _retenciones_registro(await _calcular_retenciones(self.repo, tenant, registro, ids))

        cuotas, periodicidad = 1, MENSUAL
        if registro.tipo_credito_id is not None:
            datos_credito = await self.repo.datos_tipo_credito(tenant, registro.tipo_credito_id)
            if datos_credito is None:
                raise ReferenciaInvalida("TIPO DE CRÉDITO NO VÁLIDO O INACTIVO")
            cuotas, periodicidad = datos_credito
        fecha_base = registro.fecha_pago or registro.fecha_emision

        registro.estado = ESTADO_PROCESADA
        registro.procesado_en = self.reloj.ahora()
        registro.procesado_por = tenant.usuario_id
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = registro.procesado_en
        guardado = await self.repo.reemplazar(registro, tenant)

        await self.cuentas.crear_cuotas(
            tenant,
            proveedor_id=registro.proveedor_id,
            documento_id=compra_id,
            total=registro.total,
            fecha_emision=registro.fecha_emision,
            fecha_base=fecha_base,
            cuotas=cuotas,
            periodicidad=periodicidad,
            retencion=redondear(sum((r.valor_retenido for r in registro.retenciones), Decimal("0"))),
        )
        await self.repo.actualizar_precios_compra(tenant, guardado)
        await self.repo.confirmar()
        return guardado


class ActualizarDetallesCompraUseCase(_CasoBase):
    """PATCH de una PROCESADA: notas, autorización, fecha de autorización, sustento y retenciones.

    Cambiar las retenciones recalcula las cuotas CxP (sin abonos); con pagos aplicados se rechaza.
    """

    def __init__(self, repo: CompraRepository, reloj: RelojPort, cuentas: CuentasPorPagarPort) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas

    async def execute(self, compra_id: int, datos: DetallesEntrada, tenant: ContextoTenant) -> CompraRegistro:
        registro = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if registro is None:
            raise CompraNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise CompraNoEditable("SOLO SE EDITAN LOS DETALLES DE UNA COMPRA PROCESADA")
        if datos.retenciones_ids is not None:
            await _validar_retenciones_pedidas(self.repo, tenant, datos.retenciones_ids)
        if datos.notas is not None:
            registro.notas = _texto(datos.notas)
        if datos.numero_autorizacion is not None:
            registro.numero_autorizacion = reglas.validar_autorizacion(datos.numero_autorizacion)
        if datos.fecha_autorizacion_sri is not None:
            registro.fecha_autorizacion_sri = datos.fecha_autorizacion_sri
        registro.sustento_tributario_id = datos.sustento_tributario_id or registro.sustento_tributario_id
        await self.repo.validar_referencias(tenant, registro)
        if datos.retenciones_ids is not None:
            nuevas = _retenciones_registro(
                await _calcular_retenciones(self.repo, tenant, registro, datos.retenciones_ids)
            )
            if _firma_retenciones(nuevas) != _firma_retenciones(registro.retenciones):
                if await self.cuentas.tiene_abonos(tenant, compra_id):
                    raise CompraConAbonos("NO SE PUEDEN CAMBIAR LAS RETENCIONES: LA COMPRA TIENE PAGOS APLICADOS")
                await self.cuentas.recalcular_retencion(
                    tenant, compra_id, sum((r.valor_retenido for r in nuevas), Decimal("0"))
                )
            registro.retenciones = nuevas
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = self.reloj.ahora()
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class IngresarStockCompraUseCase(_CasoBase):
    """Un movimiento INGRESO por bodega. Las líneas ya ingresadas se omiten: doble clic no duplica."""

    def __init__(self, repo: CompraRepository, reloj: RelojPort, inventario: InventarioPort) -> None:
        super().__init__(repo, reloj)
        self.inventario = inventario

    async def execute(self, compra_id: int, lineas: list[tuple[int, int]], tenant: ContextoTenant) -> CompraRegistro:
        registro = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if registro is None:
            raise CompraNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise CompraNoProcesable("SOLO SE INGRESA STOCK DE UNA COMPRA PROCESADA")
        if not lineas:
            raise LineasInvalidas("INDIQUE LA BODEGA DE LAS LÍNEAS A INGRESAR")
        nombres = await self.repo.nombres(tenant, registro)
        por_id = {i.id: i for i in registro.items}
        por_bodega: dict[int, list[ItemRegistro]] = {}
        for item_id, bodega_id in lineas:
            item = por_id.get(item_id)
            if item is None:
                raise ReferenciaInvalida("LA LÍNEA NO PERTENECE A ESTA COMPRA")
            if item.producto_id is None or not nombres.producto_inventario.get(item.producto_id, False):
                raise ItemNoIngresable()
            if item.movimiento_inventario_id is not None:
                continue
            if any(x is item for x in por_bodega.get(bodega_id, [])):
                continue
            por_bodega.setdefault(bodega_id, []).append(item)
        if not por_bodega:
            return registro

        ahora = self.reloj.ahora()
        for bodega_id, items in por_bodega.items():
            movimiento_id = await self.inventario.ingresar_compra(
                tenant,
                compra_id=compra_id,
                numero=registro.numero_documento,
                fecha=registro.fecha_emision,
                proveedor_nombre=nombres.proveedor_nombre,
                proveedor_identificacion=nombres.proveedor_identificacion,
                usuario_nombre=nombres.usuarios.get(tenant.usuario_id),
                bodega_id=bodega_id,
                lineas=[(i.producto_id, i.cantidad) for i in items],
            )
            if movimiento_id is None:
                raise ItemNoIngresable()
            for item in items:
                item.movimiento_inventario_id = movimiento_id
                item.inventario_ingresado_en = ahora

        pendientes = [
            i for i in registro.items
            if i.producto_id is not None and nombres.producto_inventario.get(i.producto_id, False)
            and i.movimiento_inventario_id is None
        ]
        if not pendientes:
            registro.inventario_ingresado_en = ahora
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class AnularCompraUseCase(_CasoBase):
    """Todo o nada en una transacción. Orden de bloqueo fijo: compra, cuotas, existencias.

    Si el reverso de stock no alcanza, StockInsuficiente sale antes del commit y nada queda guardado.
    """

    def __init__(
        self,
        repo: CompraRepository,
        reloj: RelojPort,
        cuentas: CuentasPorPagarPort,
        inventario: InventarioPort,
        notas: NotasCreditoPort,
    ) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas
        self.inventario = inventario
        self.notas = notas

    async def execute(self, compra_id: int, motivo: str | None, tenant: ContextoTenant) -> CompraRegistro:
        texto = (motivo or "").strip().upper()
        if not texto:
            raise MotivoRequerido()
        registro = await self.repo.obtener(compra_id, tenant, bloquear=True)
        if registro is None:
            raise CompraNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise CompraNoAnulable()
        if await self.notas.vigentes(tenant, compra_id):
            raise CompraConAbonos()
        if await self.cuentas.tiene_abonos(tenant, compra_id):
            raise CompraConAbonos()
        nombres = await self.repo.nombres(tenant, registro)
        await self.cuentas.anular_cuotas(tenant, compra_id)
        await self.inventario.revertir_compra(
            tenant,
            compra_id=compra_id,
            numero=registro.numero_documento,
            fecha=registro.fecha_emision,
            proveedor_nombre=nombres.proveedor_nombre,
            proveedor_identificacion=nombres.proveedor_identificacion,
            usuario_nombre=nombres.usuarios.get(tenant.usuario_id),
            motivo=texto,
        )
        ahora = self.reloj.ahora()
        registro.estado = ESTADO_ANULADA
        registro.motivo_anulacion = texto
        registro.anulado_en = ahora
        registro.anulado_por = tenant.usuario_id
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado
