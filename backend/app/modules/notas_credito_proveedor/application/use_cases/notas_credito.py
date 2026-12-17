"""Casos de uso de notas de crédito de proveedor: borrador, procesar (aplica a CxP y devuelve stock), anular, reasignar y lecturas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from app.modules.notas_credito_proveedor.application.dto import (
    ContextoTenant,
    ItemRegistro,
    NotaCreditoEntrada,
    NotaCreditoRegistro,
)
from app.modules.notas_credito_proveedor.application.ports.repositorios import (
    CompraNc,
    ComprasPort,
    CuentasPorPagarPort,
    CuotaDescontada,
    FiltrosNc,
    InventarioPort,
    MovimientoNc,
    NcRepository,
    NombresNc,
    RelojPort,
)
from app.modules.notas_credito_proveedor.domain import reglas
from app.modules.notas_credito_proveedor.domain.exceptions import (
    NcAutorizacionInvalida,
    NcBodegaRequerida,
    NcCantidadExcedida,
    NcCompraAnulada,
    NcCompraNoProcesada,
    NcCuotaAnulada,
    NcFechaFutura,
    NcFechaRequerida,
    NcLineasInvalidas,
    NcMotivoRequerido,
    NcNoAnulable,
    NcNoEditable,
    NcNoEliminable,
    NcNoEncontrada,
    NcNoProcesable,
    NcNoReasignable,
    NcNumeroDuplicado,
    NcReasignacionInvalida,
    NcReferenciaInvalida,
)
from app.shared.domain.dinero import CERO, redondear

ESTADO_BORRADOR = "BORRADOR"
ESTADO_PROCESADA = "PROCESADA"
ESTADO_ANULADA = "ANULADA"
ESTADO_COMPRA_PROCESADA = "PROCESADA"
ESTADO_CUOTA_ANULADA = "ANULADA"
ORIGEN_TIPO = "NOTA_CREDITO_PROVEEDOR"


@dataclass(frozen=True)
class AsignacionEntrada:
    cuota_id: int
    monto: Decimal


@dataclass
class DetalleNc:
    registro: NotaCreditoRegistro
    nombres: NombresNc
    cuotas: list[CuotaDescontada]
    movimientos: list[MovimientoNc]
    reasignaciones: list
    puede_editar: bool
    puede_procesar: bool
    puede_anular: bool
    puede_reasignar: bool
    puede_eliminar: bool
    porcentaje: str = ""
    aplicaciones_vigentes: list = field(default_factory=list)


def _texto(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpio = valor.strip().upper()
    return limpio or None


def _construir(
    entrada: NotaCreditoEntrada,
    tenant: ContextoTenant,
    hoy: date,
    compra: CompraNc,
    devueltas: dict[int, Decimal],
    nota_id: int | None,
) -> NotaCreditoRegistro:
    """Valida y calcula todo en backend. Precio, descuento e impuesto salen de la línea de compra."""
    numero = reglas.normalizar_numero(entrada.numero)
    tipo = reglas.validar_tipo(entrada.tipo)
    if entrada.fecha_emision is None:
        raise NcFechaRequerida()
    if entrada.fecha_emision > hoy:
        raise NcFechaFutura()
    if compra.estado != ESTADO_COMPRA_PROCESADA:
        raise NcCompraNoProcesada()
    if not entrada.items:
        raise NcLineasInvalidas("LA NOTA DE CRÉDITO DEBE TENER AL MENOS UNA LÍNEA")
    por_id = {i.id: i for i in compra.items}
    vistos: set[int] = set()
    items: list[ItemRegistro] = []
    for linea in entrada.items:
        origen = por_id.get(linea.compra_item_id)
        if origen is None:
            raise NcReferenciaInvalida("LA LÍNEA NO PERTENECE A LA COMPRA")
        if linea.compra_item_id in vistos:
            raise NcLineasInvalidas("LA MISMA LÍNEA DE LA COMPRA NO PUEDE REPETIRSE")
        vistos.add(linea.compra_item_id)
        if linea.cantidad <= 0:
            raise NcLineasInvalidas("LA CANTIDAD DEBE SER MAYOR QUE CERO")
        disponible = origen.cantidad - devueltas.get(origen.id, CERO)
        if linea.cantidad > disponible:
            raise NcCantidadExcedida()
        bodega = linea.bodega_id if linea.bodega_id is not None else origen.bodega_id
        if tipo == reglas.TIPO_DEVOLUCION and origen.producto_id is not None and bodega is None:
            raise NcBodegaRequerida()
        items.append(
            ItemRegistro(
                id=None,
                compra_item_id=origen.id,
                producto_id=origen.producto_id,
                servicio_id=origen.servicio_id,
                bodega_id=bodega,
                descripcion=_texto(origen.descripcion) or "",
                cantidad=linea.cantidad,
                precio_unitario=origen.precio_unitario,
                descuento_porcentaje=origen.descuento_porcentaje,
                tipo_impuesto=origen.tipo_impuesto,
            )
        )
    totales = reglas.calcular_totales(
        [reglas.EntradaLinea(i.cantidad, i.precio_unitario, i.descuento_porcentaje, i.tipo_impuesto) for i in items]
    )
    for item, linea_calc in zip(items, totales.lineas):
        item.subtotal = linea_calc.subtotal
        item.iva_amount = linea_calc.iva
        item.total = linea_calc.total
    if totales.total <= 0:
        raise NcLineasInvalidas("EL TOTAL DE LA NOTA DE CRÉDITO DEBE SER MAYOR QUE CERO")
    autorizacion = reglas.validar_autorizacion(entrada.numero_autorizacion) if entrada.numero_autorizacion else None
    return NotaCreditoRegistro(
        id=nota_id,
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        usuario_id=tenant.usuario_id,
        numero=numero,
        compra_id=compra.id,
        proveedor_id=compra.proveedor_id,
        tipo=tipo,
        estado=ESTADO_BORRADOR,
        fecha_emision=entrada.fecha_emision,
        motivo_codigo=_texto(entrada.motivo_codigo),
        motivo=_texto(entrada.motivo),
        observacion=_texto(entrada.observacion),
        numero_autorizacion=autorizacion,
        clave_acceso=(entrada.clave_acceso or "").strip() or None,
        subtotal_15=totales.subtotal_15,
        subtotal_5=totales.subtotal_5,
        subtotal_0=totales.subtotal_0,
        subtotal_objeto=totales.subtotal_objeto,
        subtotal_exento=totales.subtotal_exento,
        iva_15=totales.iva_15,
        iva_5=totales.iva_5,
        descuento=totales.descuento,
        total=totales.total,
        items=items,
    )


async def _validar_numero_libre(repo: NcRepository, tenant: ContextoTenant, registro: NotaCreditoRegistro, excluir: int | None) -> None:
    if await repo.numero_ocupado(tenant, registro.proveedor_id, registro.numero, excluir):
        raise NcNumeroDuplicado()


async def _devueltas(repo: NcRepository, tenant: ContextoTenant, compra: CompraNc, excluir: int | None) -> dict[int, Decimal]:
    return await repo.cantidades_devueltas(tenant, [i.id for i in compra.items], excluir)


async def _compra_de(compras: ComprasPort, tenant: ContextoTenant, compra_id: int) -> CompraNc:
    compra = await compras.obtener(tenant, compra_id)
    if compra is None:
        raise NcReferenciaInvalida("COMPRA NO VÁLIDA")
    return compra


class _CasoBase:
    def __init__(self, repo: NcRepository, reloj: RelojPort) -> None:
        self.repo = repo
        self.reloj = reloj


class CrearBorradorNcUseCase(_CasoBase):
    def __init__(self, repo: NcRepository, reloj: RelojPort, compras: ComprasPort) -> None:
        super().__init__(repo, reloj)
        self.compras = compras

    async def execute(self, entrada: NotaCreditoEntrada, tenant: ContextoTenant) -> NotaCreditoRegistro:
        compra = await _compra_de(self.compras, tenant, entrada.compra_id)
        devueltas = await _devueltas(self.repo, tenant, compra, None)
        registro = _construir(entrada, tenant, self.reloj.hoy(), compra, devueltas, None)
        registro.creado_por = tenant.usuario_id
        registro.creado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, None)
        creada = await self.repo.insertar(registro, tenant)
        await self.repo.confirmar()
        return creada


class ActualizarBorradorNcUseCase(_CasoBase):
    def __init__(self, repo: NcRepository, reloj: RelojPort, compras: ComprasPort) -> None:
        super().__init__(repo, reloj)
        self.compras = compras

    async def execute(self, nc_id: int, entrada: NotaCreditoEntrada, tenant: ContextoTenant) -> NotaCreditoRegistro:
        actual = await self.repo.obtener(nc_id, tenant, bloquear=True)
        if actual is None:
            raise NcNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise NcNoEditable()
        compra = await _compra_de(self.compras, tenant, entrada.compra_id)
        devueltas = await _devueltas(self.repo, tenant, compra, nc_id)
        registro = _construir(entrada, tenant, self.reloj.hoy(), compra, devueltas, nc_id)
        registro.creado_por, registro.creado_en = actual.creado_por, actual.creado_en
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = self.reloj.ahora()
        await _validar_numero_libre(self.repo, tenant, registro, nc_id)
        guardada = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardada


class EliminarBorradorNcUseCase(_CasoBase):
    async def execute(self, nc_id: int, tenant: ContextoTenant) -> None:
        actual = await self.repo.obtener(nc_id, tenant, bloquear=True)
        if actual is None:
            raise NcNoEncontrada()
        if actual.estado != ESTADO_BORRADOR:
            raise NcNoEliminable()
        await self.repo.marcar_eliminada(nc_id, tenant)
        await self.repo.confirmar()


class ProcesarNcUseCase(_CasoBase):
    """Transacción única: aplica el total sobre las cuotas CxP de la compra y, si es DEVOLUCION, saca stock."""

    def __init__(
        self,
        repo: NcRepository,
        reloj: RelojPort,
        compras: ComprasPort,
        cuentas: CuentasPorPagarPort,
        inventario: InventarioPort,
    ) -> None:
        super().__init__(repo, reloj)
        self.compras = compras
        self.cuentas = cuentas
        self.inventario = inventario

    async def execute(self, nc_id: int, tenant: ContextoTenant) -> NotaCreditoRegistro:
        registro = await self.repo.obtener(nc_id, tenant, bloquear=True)
        if registro is None:
            raise NcNoEncontrada()
        if registro.estado != ESTADO_BORRADOR:
            raise NcNoProcesable()
        compra = await _compra_de(self.compras, tenant, registro.compra_id)
        if compra.estado != ESTADO_COMPRA_PROCESADA:
            raise NcCompraNoProcesada()
        devueltas = await _devueltas(self.repo, tenant, compra, nc_id)
        for item in registro.items:
            origen = next(i for i in compra.items if i.id == item.compra_item_id)
            if item.cantidad > origen.cantidad - devueltas.get(origen.id, CERO):
                raise NcCantidadExcedida()

        cuotas = [c for c in await self.cuentas.listar(tenant, compra.id) if c.estado != ESTADO_CUOTA_ANULADA]
        bloqueadas = await self.cuentas.bloquear(tenant, [c.id for c in cuotas])
        disponibles = [
            reglas.CuotaDisponible(id=c.id, fecha_vencimiento=c.fecha_vencimiento, saldo=c.saldo) for c in bloqueadas
        ]
        reparto = reglas.repartir_total(registro.total, disponibles)

        ahora = self.reloj.ahora()
        await self.cuentas.abonar(tenant, reparto)
        await self.repo.registrar_aplicaciones(nc_id, tenant, reparto, ahora)
        await self.repo.reemplazar_cuotas(nc_id, reparto)

        egresado = None
        if registro.tipo == reglas.TIPO_DEVOLUCION:
            nombres = await self.repo.nombres(tenant, registro)
            egresado = await self._egresar_stock(tenant, registro, compra, nombres, ahora)

        registro.estado = ESTADO_PROCESADA
        registro.aplicado_en = ahora
        registro.procesado_en = ahora
        registro.procesado_por = tenant.usuario_id
        registro.inventario_egresado_en = egresado
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardada = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardada

    async def _egresar_stock(self, tenant, registro, compra, nombres, ahora):
        por_bodega: dict[int, list[ItemRegistro]] = {}
        for item in registro.items:
            if item.producto_id is None or not nombres.producto_inventario.get(item.producto_id, False):
                continue
            if item.bodega_id is None:
                raise NcBodegaRequerida()
            por_bodega.setdefault(item.bodega_id, []).append(item)
        if not por_bodega:
            return None
        for bodega_id, items in por_bodega.items():
            movimiento_id = await self.inventario.registrar_salida(
                tenant,
                nc_id=registro.id,
                numero=registro.numero,
                fecha=registro.fecha_emision,
                proveedor_nombre=nombres.proveedor_nombre,
                proveedor_identificacion=nombres.proveedor_identificacion,
                usuario_nombre=nombres.usuarios.get(tenant.usuario_id),
                bodega_id=bodega_id,
                lineas=[(i.producto_id, i.cantidad) for i in items],
            )
            if movimiento_id is None:
                continue
            for item in items:
                item.movimiento_inventario_id = movimiento_id
                item.inventario_egresado_en = ahora
        return ahora if any(i.movimiento_inventario_id for i in registro.items) else None


class AnularNcUseCase(_CasoBase):
    """Todo o nada. Devuelve el saldo a las cuotas y, si fue devolución, reversa la salida de stock."""

    def __init__(
        self,
        repo: NcRepository,
        reloj: RelojPort,
        compras: ComprasPort,
        cuentas: CuentasPorPagarPort,
        inventario: InventarioPort,
    ) -> None:
        super().__init__(repo, reloj)
        self.compras = compras
        self.cuentas = cuentas
        self.inventario = inventario

    async def execute(self, nc_id: int, motivo: str | None, tenant: ContextoTenant) -> NotaCreditoRegistro:
        texto = (motivo or "").strip().upper()
        if not texto:
            raise NcMotivoRequerido()
        registro = await self.repo.obtener(nc_id, tenant, bloquear=True)
        if registro is None:
            raise NcNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise NcNoAnulable()
        compra = await _compra_de(self.compras, tenant, registro.compra_id)
        if compra.estado == ESTADO_ANULADA:
            raise NcCompraAnulada()
        vigentes = await self.repo.aplicaciones_activas(nc_id)
        cuotas_ids = [cuota_id for cuota_id, _ in vigentes]
        if cuotas_ids:
            cuotas = await self.cuentas.bloquear(tenant, cuotas_ids)
            if any(c.estado == ESTADO_CUOTA_ANULADA for c in cuotas):
                raise NcCuotaAnulada()
            await self.cuentas.devolver(tenant, _sumar_por_cuota(vigentes))
        ahora = self.reloj.ahora()
        await self.repo.cancelar_aplicaciones(nc_id, tenant, ahora)

        if registro.inventario_egresado_en is not None:
            nombres = await self.repo.nombres(tenant, registro)
            await self.inventario.revertir(
                tenant,
                nc_id=nc_id,
                numero=registro.numero,
                fecha=registro.fecha_emision,
                proveedor_nombre=nombres.proveedor_nombre,
                proveedor_identificacion=nombres.proveedor_identificacion,
                usuario_nombre=nombres.usuarios.get(tenant.usuario_id),
                motivo=texto,
            )
        registro.estado = ESTADO_ANULADA
        registro.motivo_anulacion = texto
        registro.anulado_en = ahora
        registro.anulado_por = tenant.usuario_id
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardada = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardada


def _sumar_por_cuota(pares: list[tuple[int, Decimal]]) -> list[tuple[int, Decimal]]:
    acumulado: dict[int, Decimal] = {}
    for cuota_id, monto in pares:
        acumulado[cuota_id] = redondear(acumulado.get(cuota_id, CERO) + monto)
    return list(acumulado.items())


class ReasignarNcUseCase(_CasoBase):
    """Cambia cómo se reparte el total de una nota PROCESADA entre las cuotas. Queda historial antes/después."""

    def __init__(self, repo: NcRepository, reloj: RelojPort, compras: ComprasPort, cuentas: CuentasPorPagarPort) -> None:
        super().__init__(repo, reloj)
        self.compras = compras
        self.cuentas = cuentas

    async def execute(self, nc_id: int, asignaciones: list[AsignacionEntrada], tenant: ContextoTenant) -> NotaCreditoRegistro:
        registro = await self.repo.obtener(nc_id, tenant, bloquear=True)
        if registro is None:
            raise NcNoEncontrada()
        if registro.estado != ESTADO_PROCESADA:
            raise NcNoReasignable()
        compra = await _compra_de(self.compras, tenant, registro.compra_id)
        if compra.estado == ESTADO_ANULADA:
            raise NcCompraAnulada()
        if not asignaciones:
            raise NcReasignacionInvalida("INDIQUE LAS CUOTAS Y LOS MONTOS")
        ids = [a.cuota_id for a in asignaciones]
        if len(set(ids)) != len(ids):
            raise NcReasignacionInvalida("CUOTA REPETIDA EN LA REASIGNACIÓN")
        if any(a.monto <= 0 for a in asignaciones):
            raise NcReasignacionInvalida("CADA MONTO DEBE SER MAYOR QUE CERO")
        if redondear(sum((a.monto for a in asignaciones), CERO)) != registro.total:
            raise NcReasignacionInvalida("LA SUMA DE LAS CUOTAS DEBE SER IGUAL AL TOTAL DE LA NOTA DE CRÉDITO")
        de_compra = {c.id for c in await self.cuentas.listar(tenant, compra.id)}
        if not set(ids) <= de_compra:
            raise NcReferenciaInvalida("LA CUOTA NO PERTENECE A LA COMPRA")
        cuotas = await self.cuentas.bloquear(tenant, ids)
        if any(c.estado == ESTADO_CUOTA_ANULADA for c in cuotas):
            raise NcCuotaAnulada()

        antes = await self.repo.aplicaciones_activas(nc_id)
        antes_suma = _sumar_por_cuota(antes)
        despues = [(a.cuota_id, redondear(a.monto)) for a in asignaciones]
        if sorted(antes_suma) == sorted(despues):
            raise NcReasignacionInvalida("LA REASIGNACIÓN NO CAMBIA NINGUNA CUOTA")

        ahora = self.reloj.ahora()
        await self.cuentas.devolver(tenant, antes_suma)
        await self.cuentas.abonar(tenant, despues)
        await self.repo.cancelar_aplicaciones(nc_id, tenant, ahora)
        await self.repo.registrar_aplicaciones(nc_id, tenant, despues, ahora)
        await self.repo.reemplazar_cuotas(nc_id, despues)
        await self.repo.registrar_reasignacion(
            nc_id, tenant, _a_json(antes_suma), _a_json(despues), ahora
        )
        registro.actualizado_por = tenant.usuario_id
        registro.actualizado_en = ahora
        guardada = await self.repo.reemplazar(registro, tenant)
        await self.repo.confirmar()
        return guardada


def _a_json(pares: list[tuple[int, Decimal]]) -> list[dict]:
    return [{"cuota_id": cuota_id, "monto": str(monto)} for cuota_id, monto in sorted(pares)]


class ListarNcUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosNc, tenant: ContextoTenant):
        return await self.repo.listar(filtros, tenant)


class ListarAuditoriaNcUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosNc, tenant: ContextoTenant):
        return await self.repo.auditoria(filtros, tenant)


class ExportarNcUseCase(_CasoBase):
    async def execute(self, filtros: FiltrosNc, tenant: ContextoTenant):
        filas, _total, totales = await self.repo.listar(filtros, tenant)
        empresa = await self.repo.datos_empresa(tenant)
        usuario = await self.repo.nombre_usuario(tenant.usuario_id)
        return filas, totales, empresa, usuario


class ObtenerNcUseCase(_CasoBase):
    """Detalle: cabecera, nombres, cuotas descontadas, movimientos de stock, reasignaciones y banderas."""

    def __init__(self, repo: NcRepository, reloj: RelojPort, cuentas: CuentasPorPagarPort, inventario: InventarioPort, compras: ComprasPort) -> None:
        super().__init__(repo, reloj)
        self.cuentas = cuentas
        self.inventario = inventario
        self.compras = compras

    async def execute(self, nc_id: int, tenant: ContextoTenant) -> DetalleNc:
        registro = await self.repo.obtener(nc_id, tenant)
        if registro is None:
            raise NcNoEncontrada()
        nombres = await self.repo.nombres(tenant, registro)
        cuotas_info = {c.id: c for c in await self.cuentas.listar(tenant, registro.compra_id)}
        descontadas = [
            CuotaDescontada(
                cuota_id=cuota_id,
                numero_cuota=cuotas_info[cuota_id].numero_cuota if cuota_id in cuotas_info else 0,
                fecha_vencimiento=cuotas_info[cuota_id].fecha_vencimiento if cuota_id in cuotas_info else None,
                monto=monto,
            )
            for cuota_id, monto in await self.repo.cuotas_descontadas(nc_id)
        ]
        movimientos = await self.inventario.movimientos(tenant, nc_id)
        reasignaciones = await self.repo.historial_reasignaciones(nc_id)
        compra = await self.compras.obtener(tenant, registro.compra_id)
        bloqueo_cuota = any(c.estado == ESTADO_CUOTA_ANULADA for c in cuotas_info.values())
        procesada = registro.estado == ESTADO_PROCESADA
        puede_anular = (
            procesada
            and not bloqueo_cuota
            and compra is not None
            and compra.estado != ESTADO_ANULADA
        )
        return DetalleNc(
            registro=registro,
            nombres=nombres,
            cuotas=descontadas,
            movimientos=movimientos,
            reasignaciones=reasignaciones,
            puede_editar=registro.estado == ESTADO_BORRADOR,
            puede_procesar=registro.estado == ESTADO_BORRADOR,
            puede_anular=puede_anular,
            puede_reasignar=procesada and compra is not None and compra.estado != ESTADO_ANULADA,
            puede_eliminar=registro.estado == ESTADO_BORRADOR,
        )
