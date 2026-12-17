"""Casos de uso de notas de venta en compras: borrador, vista previa, procesar, detalles, ingreso de stock, anulación y lecturas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from app.modules.notas_venta_compra.application.dto import (
    ContextoTenant,
    ItemEntrada,
    ItemRegistro,
    NotaEntrada,
    NotaRegistro,
)
from app.modules.notas_venta_compra.application.ports.repositorios import (
    CuentasPorPagarPort,
    CuotaNota,
    FiltrosNotas,
    InventarioPort,
    MovimientoNota,
    NombresNota,
    NotaRepository,
    PagoAplicadoNota,
    PagosAplicadosPort,
    RelojPort,
)
from app.modules.notas_venta_compra.domain import reglas
from app.modules.notas_venta_compra.domain.exceptions import (
    NotaAutorizacionInvalida,
    NotaConAbonos,
    NotaFechaFutura,
    NotaFechaRequerida,
    NotaItemNoIngresable,
    NotaLineasInvalidas,
    NotaMotivoRequerido,
    NotaNoAnulable,
    NotaNoEditable,
    NotaNoEliminable,
    NotaNoEncontrada,
    NotaNoProcesable,
    NotaNumeroDuplicado,
    NotaReferenciaInvalida,
)
from app.shared.domain.cuotas import MENSUAL, Cuota, construir_cronograma

ESTADO_BORRADOR = "BORRADOR"
ESTADO_PROCESADA = "PROCESADA"
ESTADO_ANULADA = "ANULADA"


@dataclass(frozen=True)
class ProcesarEntrada:
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None


@dataclass(frozen=True)
class DetallesEntrada:
    notas: str | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None


@dataclass
class VistaPrevia:
    registro: NotaRegistro
    cronograma: list[Cuota] = field(default_factory=list)


@dataclass
class DetalleNota:
    registro: NotaRegistro
    nombres: NombresNota
    cuotas: list[CuotaNota]
    movimientos: list[MovimientoNota]
    tiene_abonos: bool
    porcentaje: str
    puede_editar: bool
    puede_procesar: bool
    puede_ingresar_stock: bool
    puede_anular: bool
    puede_eliminar: bool
    pagos_aplicados: list[PagoAplicadoNota] = field(default_factory=list)


def _texto(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpio = valor.strip().upper()
    return limpio or None


def _normalizar_items(items: list[ItemEntrada]) -> list[ItemRegistro]:
    resultado: list[ItemRegistro] = []
    for item in items:
        if (item.producto_id is None) == (item.servicio_id is None):
            raise NotaLineasInvalidas("CADA LÍNEA DEBE SER UN PRODUCTO O UN SERVICIO")
        descripcion = _texto(item.descripcion)
        if descripcion is None:
            raise NotaLineasInvalidas("CADA LÍNEA DEBE TENER DESCRIPCIÓN")
        if item.cantidad <= 0:
            raise NotaLineasInvalidas("LA CANTIDAD DEBE SER MAYOR QUE CERO")
        if item.precio_unitario < 0:
            raise NotaLineasInvalidas("EL PRECIO UNITARIO NO PUEDE SER NEGATIVO")
        if not 0 <= item.descuento_porcentaje <= 100:
            raise NotaLineasInvalidas("EL DESCUENTO DEBE ESTAR ENTRE 0 Y 100")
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


def _construir(entrada: NotaEntrada, tenant: ContextoTenant, hoy: date) -> NotaRegistro:
    """Valida y calcula todo en backend. Ignora cualquier total que venga del cliente (no existe en el contrato)."""
    numero = reglas.normalizar_numero(entrada.numero_nota)
    if entrada.fecha_emision is None:
        raise NotaFechaRequerida()
    if entrada.fecha_emision > hoy:
        raise NotaFechaFutura()
    items = _normalizar_items(entrada.items)
    totales = reglas.calcular_totales(
        [reglas.EntradaLinea(i.cantidad, i.precio_unitario, i.descuento_porcentaje, i.tipo_impuesto) for i in items]
    )
    for item, linea in zip(items, totales.lineas):
        item.subtotal = linea.subtotal
        item.iva_amount = linea.iva
        item.total = linea.total
    autorizacion = reglas.validar_autorizacion(entrada.numero_autorizacion) if entrada.numero_autorizacion else None
    return NotaRegistro(
        id=None,
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        usuario_id=tenant.usuario_id,
        numero_nota=numero,
        proveedor_id=entrada.proveedor_id,
        estado=ESTADO_BORRADOR,
        fecha_emision=entrada.fecha_emision,
        fecha_vencimiento=entrada.fecha_vencimiento,
        fecha_pago=entrada.fecha_pago,
        tipo_credito_id=entrada.tipo_credito_id,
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
        items=items,
    )


async def _validar_numero_libre(repo: NotaRepository, tenant: ContextoTenant, registro: NotaRegistro, excluir: int | None) -> None:
    if await repo.numero_ocupado(tenant, registro.proveedor_id, registro.numero_nota, excluir):
        raise NotaNumeroDuplicado()


async def _cronograma_de(repo: NotaRepository, tenant: ContextoTenant, registro: NotaRegistro) -> list[Cuota]:
    cuotas, periodicidad = 1, MENSUAL
    if registro.tipo_credito_id is not None:
        datos = await repo.datos_tipo_credito(tenant, registro.tipo_credito_id)
        if datos is None:
            raise NotaReferenciaInvalida("TIPO DE CRÉDITO NO VÁLIDO O INACTIVO")
        cuotas, periodicidad = datos
    fecha_base = registro.fecha_pago or registro.fecha_emision
    return construir_cronograma(registro.total, cuotas, fecha_base, periodicidad)


class _CasoBase:
    def __init__(self, repo: NotaRepository, reloj: RelojPort) -> None:
        self.repo = repo
        self.reloj = reloj


class CrearBorradorNotaUseCase(_CasoBase):
    async def execute(self, entrada: NotaEntrada, tenant: ContextoTenant) -> NotaRegistro:
        registro = _construir(entrada, tenant, self.reloj.hoy())
        registro.creado_por = tenant.usuario_id
        registro.creado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, None)
        await self.repo.validar_referencias(tenant, registro)
        creado = await self.repo.insertar(registro, tenant)
        await self.repo.confirmar()
        return creado


class ActualizarBorradorNotaUseCase(_CasoBase):
    async def execute(self, nota_id: int, entrada: NotaEntrada, tenant: ContextoTenant) -> NotaRegistro:
        actual = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if actual is None:
            raise NotaNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise NotaNoEditable()
        registro = _construir(entrada, tenant, self.reloj.hoy())
        registro.id = nota_id
        registro.creado_por, registro.creado_en = actual.creado_por, actual.creado_en
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, nota_id)
        await self.repo.validar_referencias(tenant, registro)
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class EliminarBorradorNotaUseCase(_CasoBase):
    async def execute(self, nota_id: int, tenant: ContextoTenant) -> None:
        actual = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if actual is None:
            raise NotaNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise NotaNoEliminable()
        await self.repo.marcar_eliminada(nota_id, tenant)
        await self.repo.confirmar()


class ListarNotasUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosNotas, tenant: ContextoTenant):
        return await self.repo.listar(filtros, tenant)


class ListarAuditoriaNotasUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosNotas, tenant: ContextoTenant):
        return await self.repo.auditoria(filtros, tenant)


class ExportarNotasUseCase(_CasoBase):
    """Todas las filas filtradas (sin paginar) con totales, empresa y usuario para el encabezado."""

    async def execute(self, filtros: FiltrosNotas, tenant: ContextoTenant):
        filas, _total, totales = await self.repo.listar(filtros, tenant)
        empresa = await self.repo.datos_empresa(tenant)
        usuario = await self.repo.nombre_usuario(tenant.usuario_id)
        return filas, totales, empresa, usuario


class CatalogoItemsNotasUseCase(_CasoBase):
    async def execute(self, tenant: ContextoTenant, busqueda: str | None, proveedor_id: int | None) -> list[dict]:
        return await self.repo.catalogo_items(tenant, busqueda, proveedor_id)


class VistaPreviaNotaUseCase(_CasoBase):
    """Misma lógica que al guardar y procesar: líneas, totales y cronograma."""

    async def execute(self, entrada: NotaEntrada, tenant: ContextoTenant) -> VistaPrevia:
        registro = _construir(entrada, tenant, self.reloj.hoy())
        await self.repo.validar_referencias(tenant, registro)
        cronograma = await _cronograma_de(self.repo, tenant, registro)
        return VistaPrevia(registro=registro, cronograma=cronograma)


class ObtenerNotaUseCase(_CasoBase):
    """Detalle completo: cabecera, nombres, cuotas, movimientos y banderas de acción."""

    def __init__(
        self,
        repo: NotaRepository,
        reloj: RelojPort,
        cuentas: CuentasPorPagarPort,
        inventario: InventarioPort,
        pagos: PagosAplicadosPort | None = None,
    ) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas
        self.inventario = inventario
        self.pagos = pagos

    async def execute(self, nota_id: int, tenant: ContextoTenant) -> DetalleNota:
        registro = await self.repo.obtener(nota_id, tenant)
        if registro is None:
            raise NotaNoEncontrada()
        nombres = await self.repo.nombres(tenant, registro)
        cuotas = await self.cuentas.listar_cuotas(tenant, nota_id)
        movimientos = await self.inventario.movimientos_nota(tenant, nota_id)
        abonos = await self.cuentas.tiene_abonos(tenant, nota_id)
        pendientes = _pendientes_stock(registro, nombres)
        borrador = registro.estado == ESTADO_BORRADOR
        procesada = registro.estado == ESTADO_PROCESADA
        pagos_aplicados = (
            await self.pagos.de_cuotas(tenant, [c.id for c in cuotas]) if self.pagos is not None and cuotas else []
        )
        return DetalleNota(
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
        )


def _pendientes_stock(registro: NotaRegistro, nombres: NombresNota) -> list[ItemRegistro]:
    return [
        i for i in registro.items
        if i.producto_id is not None and nombres.producto_inventario.get(i.producto_id, False)
        and i.movimiento_inventario_id is None
    ]


class ProcesarNotaUseCase(_CasoBase):
    """Transacción única: BORRADOR con bloqueo, autorización y fecha, y cuotas CxP (tipo NVC)."""

    def __init__(self, repo: NotaRepository, reloj: RelojPort, cuentas: CuentasPorPagarPort) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas

    async def execute(self, nota_id: int, datos: ProcesarEntrada, tenant: ContextoTenant) -> NotaRegistro:
        registro = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if registro is None:
            raise NotaNoEncontrada()
        if registro.estado != ESTADO_BORRADOR:
            raise NotaNoProcesable()

        autorizacion = datos.numero_autorizacion if datos.numero_autorizacion is not None else registro.numero_autorizacion
        if autorizacion is None:
            raise NotaAutorizacionInvalida()
        registro.numero_autorizacion = reglas.validar_autorizacion(autorizacion)
        registro.fecha_autorizacion_sri = datos.fecha_autorizacion_sri or registro.fecha_autorizacion_sri
        if registro.fecha_autorizacion_sri is None:
            raise NotaFechaRequerida("LA FECHA DE AUTORIZACIÓN SRI ES OBLIGATORIA")
        if datos.fecha_vencimiento is not None:
            registro.fecha_vencimiento = datos.fecha_vencimiento
        if datos.fecha_pago is not None:
            registro.fecha_pago = datos.fecha_pago

        await self.repo.validar_referencias(tenant, registro)

        cuotas, periodicidad = 1, MENSUAL
        if registro.tipo_credito_id is not None:
            datos_credito = await self.repo.datos_tipo_credito(tenant, registro.tipo_credito_id)
            if datos_credito is None:
                raise NotaReferenciaInvalida("TIPO DE CRÉDITO NO VÁLIDO O INACTIVO")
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
            documento_id=nota_id,
            total=registro.total,
            fecha_emision=registro.fecha_emision,
            fecha_base=fecha_base,
            cuotas=cuotas,
            periodicidad=periodicidad,
        )
        await self.repo.confirmar()
        return guardado


class ActualizarDetallesNotaUseCase(_CasoBase):
    """PATCH de una PROCESADA: notas, autorización y fecha de autorización."""

    async def execute(self, nota_id: int, datos: DetallesEntrada, tenant: ContextoTenant) -> NotaRegistro:
        registro = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if registro is None:
            raise NotaNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise NotaNoEditable("SOLO SE EDITAN LOS DETALLES DE UNA NOTA DE VENTA PROCESADA")
        if datos.notas is not None:
            registro.notas = _texto(datos.notas)
        if datos.numero_autorizacion is not None:
            registro.numero_autorizacion = reglas.validar_autorizacion(datos.numero_autorizacion)
        if datos.fecha_autorizacion_sri is not None:
            registro.fecha_autorizacion_sri = datos.fecha_autorizacion_sri
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = self.reloj.ahora()
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class IngresarStockNotaUseCase(_CasoBase):
    """Un movimiento INGRESO por bodega. Las líneas ya ingresadas se omiten: doble clic no duplica."""

    def __init__(self, repo: NotaRepository, reloj: RelojPort, inventario: InventarioPort) -> None:
        super().__init__(repo, reloj)
        self.inventario = inventario

    async def execute(self, nota_id: int, lineas: list[tuple[int, int]], tenant: ContextoTenant) -> NotaRegistro:
        registro = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if registro is None:
            raise NotaNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise NotaNoProcesable("SOLO SE INGRESA STOCK DE UNA NOTA DE VENTA PROCESADA")
        if not lineas:
            raise NotaLineasInvalidas("INDIQUE LA BODEGA DE LAS LÍNEAS A INGRESAR")
        nombres = await self.repo.nombres(tenant, registro)
        por_id = {i.id: i for i in registro.items}
        por_bodega: dict[int, list[ItemRegistro]] = {}
        for item_id, bodega_id in lineas:
            item = por_id.get(item_id)
            if item is None:
                raise NotaReferenciaInvalida("LA LÍNEA NO PERTENECE A ESTA NOTA DE VENTA")
            if item.producto_id is None or not nombres.producto_inventario.get(item.producto_id, False):
                raise NotaItemNoIngresable()
            if item.movimiento_inventario_id is not None:
                continue
            if any(x is item for x in por_bodega.get(bodega_id, [])):
                continue
            por_bodega.setdefault(bodega_id, []).append(item)
        if not por_bodega:
            return registro

        ahora = self.reloj.ahora()
        for bodega_id, items in por_bodega.items():
            movimiento_id = await self.inventario.ingresar_nota(
                tenant,
                nota_id=nota_id,
                numero=registro.numero_nota,
                fecha=registro.fecha_emision,
                proveedor_nombre=nombres.proveedor_nombre,
                proveedor_identificacion=nombres.proveedor_identificacion,
                usuario_nombre=nombres.usuarios.get(tenant.usuario_id),
                bodega_id=bodega_id,
                lineas=[(i.producto_id, i.cantidad) for i in items],
            )
            if movimiento_id is None:
                raise NotaItemNoIngresable()
            for item in items:
                item.movimiento_inventario_id = movimiento_id
                item.inventario_ingresado_en = ahora

        if not _pendientes_stock(registro, nombres):
            registro.inventario_ingresado_en = ahora
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardado = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardado


class AnularNotaUseCase(_CasoBase):
    """Todo o nada en una transacción. Orden de bloqueo fijo: nota, cuotas, existencias.

    Se bloquea con pagos vigentes. Si el reverso de stock no alcanza, StockInsuficiente sale antes del commit.
    """

    def __init__(self, repo: NotaRepository, reloj: RelojPort, cuentas: CuentasPorPagarPort, inventario: InventarioPort) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas
        self.inventario = inventario

    async def execute(self, nota_id: int, motivo: str | None, tenant: ContextoTenant) -> NotaRegistro:
        texto = (motivo or "").strip().upper()
        if not texto:
            raise NotaMotivoRequerido()
        registro = await self.repo.obtener(nota_id, tenant, bloquear=True)
        if registro is None:
            raise NotaNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise NotaNoAnulable()
        if await self.cuentas.tiene_abonos(tenant, nota_id):
            raise NotaConAbonos()
        nombres = await self.repo.nombres(tenant, registro)
        await self.cuentas.anular_cuotas(tenant, nota_id)
        await self.inventario.revertir_nota(
            tenant,
            nota_id=nota_id,
            numero=registro.numero_nota,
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
