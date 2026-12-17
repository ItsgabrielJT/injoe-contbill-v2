import json
from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.facturacion.application.dto import (
    ContextoTenant,
    CronogramaCuota,
    CronogramaFactura,
    DetalleFactura,
    EstadisticasFactura,
    MovimientoFactura,
    GuardarFacturaCommand,
    ItemFacturaCommand,
    ListarFacturasQuery,
    TotalesFactura,
)
from app.modules.facturacion.domain.entities import (
    EstadoFactura,
    Factura,
    FacturaItem,
    TipoCredito,
    TipoReceptor,
    ahora_sri,
    alinear_fecha_emision_sri,
    hoy_sri,
)
from app.modules.facturacion.domain.exceptions import (
    BodegaRequerida,
    CertificadoNoConfigurado,
    FacturaNoCancelable,
    FacturaNoEditable,
    FacturaNoEncontrada,
    FacturaSinItems,
    FacturaYaCancelada,
    FormaPagoNoEncontrada,
    ReceptorInvalido,
    TipoCreditoInvalido,
)
from app.modules.facturacion.infrastructure.automaticos_adapter import (
    CuentasPorCobrarFacturaAdaptador,
    InventarioFacturaAdaptador,
)
from app.modules.facturacion.infrastructure.persistence.repositories import SqlAlchemyFacturaRepository
from app.modules.facturacion.infrastructure.pdf_email import enviar_correo_factura, generar_pdf_factura
from app.shared.application.exportacion import (
    LIMITE_FILAS_EXPORTACION,
    DatosListadoExportacion,
    ExportacionDemasiadasFilas,
)
from app.modules.facturacion.infrastructure.sri_client import (
    consultar_autorizacion,
    es_secuencial_registrado,
    firmar_factura,
    recuperar_secuencial,
    resumen_error,
)
from app.modules.inventario.domain.entities import (
    INTENTOS_CODIGO,
    LineaMovimiento,
    MovimientoInventario,
    TipoMovimiento,
    generar_codigo_lote,
)
from app.modules.inventario.infrastructure.persistence.repositories import (
    SqlAlchemyMovimientoRepository,
    SqlAlchemyProductoRepository,
)
from app.shared.application.trazabilidad import OrigenDocumento
from app.shared.application.trazabilidad import descripcion as descripcion_trazabilidad
from app.shared.domain.cuotas import MENSUAL, construir_cronograma
def _items_desde_comando(items: list[ItemFacturaCommand]) -> list[FacturaItem]:
    resultado = []
    for item in items:
        if not item.producto_id and not item.servicio_id:
            continue
        linea = FacturaItem(
            id=None,
            producto_id=item.producto_id,
            servicio_id=item.servicio_id,
            descripcion=item.descripcion.strip(),
            codigo=item.codigo,
            cantidad=item.cantidad,
            precio_unitario=item.precio_unitario,
            descuento_porcentaje=item.descuento_porcentaje or 0,
            aplica_iva=item.aplica_iva,
            tipo_impuesto=item.tipo_impuesto,
            bodega_id=item.bodega_id,
        )
        linea.recalcular()
        resultado.append(linea)
    return resultado


def _validar_receptor(tipo: TipoReceptor, cliente_id: int | None) -> None:
    if tipo == TipoReceptor.CLIENTE and not cliente_id:
        raise ReceptorInvalido("Seleccione un cliente para facturar")
    if tipo == TipoReceptor.CONSUMIDOR_FINAL:
        return


def _nombre_cliente(factura: Factura) -> str:
    if factura.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL:
        return "CONSUMIDOR FINAL"
    return factura.cliente_nombres or "Cliente"


async def _codigo_lote(movimiento_repository: SqlAlchemyMovimientoRepository, tenant: ContextoTenant) -> str:
    for _ in range(INTENTOS_CODIGO):
        codigo = generar_codigo_lote()
        existente = await movimiento_repository.obtener_por_codigo(codigo, tenant.empresa_id, tenant.punto_emision_id)
        if existente is None:
            return codigo
    raise FacturaNoEditable("No se pudo generar el lote de inventario")


async def _lineas_salida_factura(
    factura: Factura,
    producto_repository: SqlAlchemyProductoRepository,
    tenant: ContextoTenant,
) -> dict[int, list[LineaMovimiento]]:
    por_bodega: dict[int, dict[int, LineaMovimiento]] = defaultdict(dict)
    for item in factura.items:
        if not item.producto_id:
            continue
        producto = await producto_repository.obtener_por_id(item.producto_id, tenant.empresa_id, tenant.punto_emision_id)
        if producto is None or not producto.aplica_inventario:
            continue
        if not item.bodega_id:
            raise BodegaRequerida(f"{item.descripcion} requiere bodega para descontar stock")
        actual = por_bodega[item.bodega_id].get(item.producto_id)
        if actual:
            actual.cantidad += Decimal(item.cantidad)
            continue
        por_bodega[item.bodega_id][item.producto_id] = LineaMovimiento(
            producto_id=item.producto_id,
            cantidad=Decimal(item.cantidad),
            stock_origen_despues=Decimal("0"),
            producto_codigo=item.codigo,
            producto_nombre=item.descripcion,
        )
    return {bodega_id: list(lineas.values()) for bodega_id, lineas in por_bodega.items()}


async def _registrar_salida_factura(
    factura: Factura,
    producto_repository: SqlAlchemyProductoRepository,
    movimiento_repository: SqlAlchemyMovimientoRepository,
    tenant: ContextoTenant,
    session: AsyncSession,
) -> None:
    """Salida de inventario de la factura autorizada, con origen (factura, cliente, usuario). Idempotente.
    Solo flush: quien llama confirma. Si falla, lanza y quien llama guarda el error en error_inventario."""
    if factura.estado != EstadoFactura.AUTORIZADA:
        return
    if await movimiento_repository.existe_por_nota(f"Factura: {factura.numero},", tenant.empresa_id, tenant.punto_emision_id):
        return  # salida de facturas anteriores a fase 5 (sin origen): ya existe
    inventario = InventarioFacturaAdaptador(session)
    if await inventario.tiene_salida(tenant, factura.id):
        return
    por_bodega = await _lineas_salida_factura(factura, producto_repository, tenant)
    for bodega_id, lineas in por_bodega.items():
        await inventario.registrar_salida(tenant, factura, bodega_id, lineas)


async def _revertir_salida_factura(
    factura: Factura,
    movimiento_repository: SqlAlchemyMovimientoRepository,
    tenant: ContextoTenant,
    session: AsyncSession,
    motivo: str,
) -> None:
    """Reverso de la salida: INGRESO en la misma bodega con motivo y movimiento_reversado_id. Solo flush.
    Las salidas de facturas anteriores a fase 5 (sin origen, identificadas por su nota) también se revierten."""
    await InventarioFacturaAdaptador(session).revertir_salida(tenant, factura, motivo)
    nota_reverso = f"Reverso por cancelación de factura {factura.numero}"
    if await movimiento_repository.existe_por_nota(nota_reverso, tenant.empresa_id, tenant.punto_emision_id):
        return
    movimientos = await movimiento_repository.listar_por_nota_prefijo(
        f"Factura: {factura.numero},", tenant.empresa_id, tenant.punto_emision_id
    )
    for movimiento in movimientos:
        if movimiento.tipo != TipoMovimiento.SALIDA or not movimiento.lineas:
            continue
        await movimiento_repository.registrar_sin_commit(
            MovimientoInventario(
                id=None,
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                codigo=await _codigo_lote(movimiento_repository, tenant),
                tipo=TipoMovimiento.INGRESO,
                bodega_id=movimiento.bodega_id,
                nota=nota_reverso,
                origen_tipo="FACTURA",
                origen_id=factura.id,
                origen_numero=factura.numero,
                origen_fecha=factura.fecha_autorizacion.date() if factura.fecha_autorizacion else factura.fecha_emision,
                tercero_nombre=factura.cliente_nombres,
                tercero_identificacion=factura.cliente_identificacion,
                usuario_id=tenant.usuario_id,
                motivo=motivo,
                movimiento_reversado_id=movimiento.id,
                lineas=[
                    LineaMovimiento(
                        producto_id=linea.producto_id,
                        cantidad=linea.cantidad,
                        stock_origen_despues=Decimal("0"),
                        producto_codigo=linea.producto_codigo,
                        producto_nombre=linea.producto_nombre,
                    )
                    for linea in movimiento.lineas
                ],
            )
        )


def _mensaje_error(exc: Exception) -> str:
    return str(getattr(exc, "mensaje", None) or exc or type(exc).__name__).upper()


async def _paso_automatico(repository, factura: Factura, campo: str, operacion) -> None:
    """Paso automático de una factura AUTORIZADA (salida de inventario o CxC).
    Si falla, la factura sigue AUTORIZADA y el error queda en `campo` para REINTENTAR; si sale bien, limpia el error."""
    try:
        await operacion()
        await repository.actualizar_automaticos(factura.id, factura.empresa_id, factura.punto_emision_id, {campo: None})
    except Exception as exc:
        await repository.session.rollback()
        await repository.actualizar_automaticos(
            factura.id, factura.empresa_id, factura.punto_emision_id, {campo: _mensaje_error(exc)}
        )


async def _condiciones_credito(repository, factura: Factura) -> tuple[int, str]:
    """Cuotas y periodicidad: sin tipo de crédito es contado (1 cuota)."""
    if factura.tipo_credito_id is None:
        return 1, MENSUAL
    tipo = await repository.obtener_tipo_credito(factura.tipo_credito_id, factura.empresa_id, factura.punto_emision_id)
    if tipo is None:
        raise TipoCreditoInvalido()
    return tipo.cuotas, tipo.periodicidad


async def _generar_cuentas_cobrar(repository, factura: Factura, tenant: ContextoTenant) -> None:
    """CxC automática: idempotente. Consumidor final no genera CxC. Fecha base: fecha_pago o fecha_emision."""
    if factura.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL or not factura.cliente_id:
        return
    cuotas, periodicidad = await _condiciones_credito(repository, factura)
    fecha_base = factura.fecha_pago or factura.fecha_emision
    await CuentasPorCobrarFacturaAdaptador(repository.session).generar(
        tenant, factura, cuotas=cuotas, periodicidad=periodicidad, fecha_base=fecha_base
    )
    await repository.session.commit()


async def _validar_tipo_credito(
    repository, tipo_receptor: TipoReceptor, tipo_credito_id: int | None, tenant: ContextoTenant
) -> TipoCredito | None:
    if tipo_credito_id is None:
        return None
    if tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL:
        raise TipoCreditoInvalido("EL CONSUMIDOR FINAL NO ADMITE TIPO DE CRÉDITO")
    tipo = await repository.obtener_tipo_credito(tipo_credito_id, tenant.empresa_id, tenant.punto_emision_id)
    if tipo is None or not tipo.aplica_venta or not tipo.activo:
        raise TipoCreditoInvalido()
    return tipo


async def _validar_forma_pago(repository, forma_pago_id: int | None, tenant: ContextoTenant) -> None:
    if forma_pago_id is None:
        return
    if not await repository.forma_pago_venta_valida(forma_pago_id, tenant.empresa_id, tenant.punto_emision_id):
        raise FormaPagoNoEncontrada()


class ListarFacturasUseCase:
    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, query: ListarFacturasQuery, tenant: ContextoTenant) -> tuple[list[Factura], int]:
        return await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, query)

    async def totales(self, query: ListarFacturasQuery, tenant: ContextoTenant) -> TotalesFactura:
        return await self.repository.totales(tenant.empresa_id, tenant.punto_emision_id, query)


def fila_factura(factura: Factura) -> dict:
    return {
        "numero": factura.numero,
        "fecha_emision": factura.fecha_emision,
        "estado": getattr(factura.estado, "value", factura.estado),
        "tipo_receptor": getattr(factura.tipo_receptor, "value", factura.tipo_receptor),
        "cliente_identificacion": factura.cliente_identificacion,
        "cliente": factura.cliente_nombres,
        "forma_pago": factura.forma_pago_nombre,
        "fecha_vencimiento": factura.fecha_vencimiento,
        "subtotal": (
            factura.subtotal_15 + factura.subtotal_5 + factura.subtotal_0 + factura.subtotal_objeto + factura.subtotal_exento
        ),
        "iva": factura.iva_15 + factura.iva_5,
        "descuento": factura.descuento,
        "total": factura.total,
        "clave_acceso": factura.clave_acceso,
        "numero_autorizacion": factura.numero_autorizacion,
    }


class ExportarFacturasUseCase:
    """Mismas condiciones, orden y alcance de tenant que el listado; sin paginar, con tope de filas."""

    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(
        self, query: ListarFacturasQuery, tenant: ContextoTenant, usuario_id: int | None
    ) -> DatosListadoExportacion:
        pagina = replace(query, page=1, size=LIMITE_FILAS_EXPORTACION + 1)
        facturas, total = await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, pagina)
        if total > LIMITE_FILAS_EXPORTACION:
            raise ExportacionDemasiadasFilas(total)
        empresa, ruc, usuario = await self.repository.datos_encabezado(tenant.empresa_id, usuario_id)
        return DatosListadoExportacion(
            filas=[fila_factura(factura) for factura in facturas], empresa=empresa, ruc=ruc, usuario=usuario
        )


class EstadisticasFacturaUseCase:
    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, query: ListarFacturasQuery, tenant: ContextoTenant) -> EstadisticasFactura:
        return await self.repository.estadisticas(tenant.empresa_id, tenant.punto_emision_id, query)


class ObtenerFacturaUseCase:
    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, factura_id: int, tenant: ContextoTenant) -> Factura:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        return factura


class GuardarFacturaUseCase:
    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, command: GuardarFacturaCommand, tenant: ContextoTenant) -> Factura:
        _validar_receptor(command.tipo_receptor, command.cliente_id)
        await _validar_tipo_credito(self.repository, command.tipo_receptor, command.tipo_credito_id, tenant)
        await _validar_forma_pago(self.repository, command.forma_pago_id, tenant)
        items = _items_desde_comando(command.items)
        if not items:
            raise FacturaSinItems()

        if command.factura_id:
            factura = await self.repository.obtener(command.factura_id, tenant.empresa_id, tenant.punto_emision_id)
            if factura is None:
                raise FacturaNoEncontrada()
            if factura.estado not in {EstadoFactura.BORRADOR, EstadoFactura.RECHAZADA}:
                raise FacturaNoEditable("Solo se pueden editar facturas en borrador o rechazadas")
            if factura.estado == EstadoFactura.RECHAZADA:
                factura.estado = EstadoFactura.BORRADOR
                factura.reason_error = None
                factura.numero_autorizacion = None
                factura.fecha_autorizacion = None
        else:
            numero = await self.repository.siguiente_numero(tenant.empresa_id, tenant.punto_emision_id)
            factura = Factura(
                id=None,
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                usuario_id=tenant.usuario_id,
                numero=numero,
                tipo_receptor=command.tipo_receptor,
                estado=EstadoFactura.BORRADOR,
                fecha_emision=command.fecha_emision or hoy_sri(),
            )

        factura.tipo_receptor = command.tipo_receptor
        factura.cliente_id = None if command.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL else command.cliente_id
        factura.tipo_credito_id = None if command.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL else command.tipo_credito_id
        factura.forma_pago_id = command.forma_pago_id
        factura.fecha_emision = command.fecha_emision
        factura.fecha_vencimiento = command.fecha_vencimiento
        factura.fecha_pago = command.fecha_pago
        factura.notas = command.notas
        factura.terminos = command.terminos
        factura.items = items
        factura.recalcular()
        return await self.repository.guardar(factura)


class EliminarFacturaUseCase:
    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, factura_id: int, tenant: ContextoTenant) -> None:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        if factura.estado != EstadoFactura.BORRADOR:
            raise FacturaNoEditable("Solo se pueden eliminar facturas en borrador")
        await self.repository.eliminar(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        await self.repository.decrementar_secuencial(tenant.empresa_id, tenant.punto_emision_id, factura.numero)


class EnviarSriUseCase:
    def __init__(
        self,
        repository: SqlAlchemyFacturaRepository,
        producto_repository: SqlAlchemyProductoRepository,
        movimiento_repository: SqlAlchemyMovimientoRepository,
    ) -> None:
        self.repository = repository
        self.producto_repository = producto_repository
        self.movimiento_repository = movimiento_repository

    async def execute(self, factura_id: int, tenant: ContextoTenant) -> Factura:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        if factura.estado not in {
            EstadoFactura.BORRADOR,
            EstadoFactura.ENVIADA,
            EstadoFactura.PENDIENTE_AUTORIZACION,
            EstadoFactura.RECHAZADA,
        }:
            raise FacturaNoEditable("Esta factura no se puede reenviar al SRI")
        empresa = await self.repository.obtener_empresa(tenant.empresa_id)
        punto = await self.repository.obtener_punto(tenant.punto_emision_id)
        if empresa is None or not empresa.sri_id:
            raise CertificadoNoConfigurado()
        await _lineas_salida_factura(factura, self.producto_repository, tenant)
        if es_secuencial_registrado(factura.reason_error):
            recuperada = await _aplicar_respuesta_sri(
                self.repository,
                factura,
                empresa,
                punto,
                {
                    "errorCategory": "sri_sequential_registered",
                    "status": "pending_authorization",
                    "accessKey": factura.clave_acceso,
                    "sriMessages": [{"mensaje": "ERROR SECUENCIAL REGISTRADO"}],
                    "result": {},
                },
                tenant,
                self.producto_repository,
                self.movimiento_repository,
            )
            if recuperada.estado == EstadoFactura.AUTORIZADA:
                return recuperada
            factura = recuperada
        if factura.estado in {EstadoFactura.BORRADOR, EstadoFactura.RECHAZADA}:
            alinear_fecha_emision_sri(factura)
        factura.estado = EstadoFactura.ENVIADA
        await self.repository.guardar(factura)
        respuesta = await firmar_factura(factura, empresa, punto)
        return await _aplicar_respuesta_sri(
            self.repository, factura, empresa, punto, respuesta, tenant, self.producto_repository, self.movimiento_repository
        )


async def _autorizar_factura(
    repository,
    factura: Factura,
    empresa,
    punto,
    access_key: str | None,
    xml: str | None,
    tenant: ContextoTenant | None,
    producto_repository: SqlAlchemyProductoRepository | None,
    movimiento_repository: SqlAlchemyMovimientoRepository | None,
) -> Factura:
    factura.estado = EstadoFactura.AUTORIZADA
    if access_key:
        factura.clave_acceso = access_key
        factura.numero_autorizacion = access_key
    if xml:
        factura.xml_content = xml
    factura.fecha_autorizacion = factura.fecha_autorizacion or datetime.now()
    factura.reason_error = None
    guardada = await repository.guardar(factura)
    operador = tenant or ContextoTenant(
        empresa_id=guardada.empresa_id, punto_emision_id=guardada.punto_emision_id, usuario_id=guardada.usuario_id
    )
    if tenant and producto_repository and movimiento_repository:
        await _paso_automatico(
            repository,
            guardada,
            "error_inventario",
            lambda: _registrar_salida_factura(
                guardada, producto_repository, movimiento_repository, tenant, repository.session
            ),
        )
    await _paso_automatico(
        repository,
        guardada,
        "error_cuentas_cobrar",
        lambda: _generar_cuentas_cobrar(repository, guardada, operador),
    )
    if guardada.tipo_receptor == TipoReceptor.CLIENTE and guardada.cliente_correo:
        try:
            pdf = generar_pdf_factura(guardada, empresa, punto)
            enviar_correo_factura(guardada, guardada.xml_content, pdf, empresa)
        except Exception:
            pass
    return await repository.obtener(guardada.id, guardada.empresa_id, guardada.punto_emision_id) or guardada


async def _consultar_claves_autorizadas(*claves: str | None) -> tuple[str | None, str | None]:
    vistas: list[str] = []
    for clave in claves:
        clave_limpia = (clave or "").strip()
        if not clave_limpia or clave_limpia in vistas:
            continue
        vistas.append(clave_limpia)
        consulta = await consultar_autorizacion(clave_limpia)
        result = consulta.get("result") or consulta
        xml = result.get("xmlAuthorized") or result.get("xmlFileSigned")
        if result.get("isAuthorized") and xml:
            return clave_limpia, xml
    return None, None


async def _recuperar_autorizacion_original(factura: Factura, empresa, *claves: str | None) -> tuple[str | None, str | None]:
    if empresa and empresa.sri_id and factura.numero:
        recuperada = await recuperar_secuencial(empresa.sri_id, factura.numero)
        result = recuperada.get("result") or recuperada
        xml = result.get("xmlAuthorized") or result.get("xmlFileSigned")
        clave = result.get("accessKey")
        if result.get("isAuthorized") and xml and clave:
            return clave, xml
    return await _consultar_claves_autorizadas(*claves)


async def _aplicar_respuesta_sri(
    repository,
    factura: Factura,
    empresa,
    punto,
    respuesta: dict,
    tenant: ContextoTenant | None = None,
    producto_repository: SqlAlchemyProductoRepository | None = None,
    movimiento_repository: SqlAlchemyMovimientoRepository | None = None,
) -> Factura:
    result = respuesta.get("result") or {}
    status = respuesta.get("status") or result.get("status")
    access_key = respuesta.get("accessKey") or result.get("accessKey")
    xml = result.get("xmlFileSigned") or result.get("xmlAuthorized")
    clave_previa = factura.clave_acceso
    if result.get("isAuthorized") or status == "authorized":
        return await _autorizar_factura(
            repository, factura, empresa, punto, access_key or clave_previa, xml, tenant, producto_repository, movimiento_repository
        )
    if es_secuencial_registrado(respuesta) or es_secuencial_registrado(factura.reason_error):
        clave_original, xml_original = await _recuperar_autorizacion_original(
            factura, empresa, clave_previa, access_key
        )
        if clave_original and xml_original:
            return await _autorizar_factura(
                repository,
                factura,
                empresa,
                punto,
                clave_original,
                xml_original,
                tenant,
                producto_repository,
                movimiento_repository,
            )
        factura.estado = EstadoFactura.PENDIENTE_AUTORIZACION
        factura.clave_acceso = clave_previa or access_key
        factura.reason_error = json.dumps({
            "errorCategory": "sri_sequential_registered",
            "status": "pending_authorization",
            "message": "El secuencial ya está registrado en el SRI. Se recuperará la autorización original.",
        }, ensure_ascii=False)
        return await repository.guardar(factura)
    if access_key:
        factura.clave_acceso = access_key
    if xml:
        factura.xml_content = xml
    if status == "pending_authorization" or (result and not result.get("isAuthorized") and access_key and status != "rejected"):
        factura.estado = EstadoFactura.PENDIENTE_AUTORIZACION
        factura.reason_error = json.dumps({
            "errorCategory": respuesta.get("errorCategory"),
            "status": status,
            "message": resumen_error(respuesta),
        }, ensure_ascii=False)
        return await repository.guardar(factura)
    factura.estado = EstadoFactura.RECHAZADA
    factura.reason_error = json.dumps({
        "errorCategory": respuesta.get("errorCategory"),
        "status": status,
        "message": resumen_error(respuesta),
    }, ensure_ascii=False)
    return await repository.guardar(factura)


class ReintentarSriUseCase:
    def __init__(
        self,
        repository: SqlAlchemyFacturaRepository,
        producto_repository: SqlAlchemyProductoRepository | None = None,
        movimiento_repository: SqlAlchemyMovimientoRepository | None = None,
    ) -> None:
        self.repository = repository
        self.producto_repository = producto_repository
        self.movimiento_repository = movimiento_repository

    async def execute(self, factura_id: int, empresa_id: int, punto_emision_id: int) -> Factura | None:
        factura = await self.repository.obtener(factura_id, empresa_id, punto_emision_id)
        if factura is None:
            return None
        tenant = ContextoTenant(empresa_id=empresa_id, punto_emision_id=punto_emision_id, usuario_id=factura.usuario_id)
        reason = factura.reason_error or ""
        reintentable = (
            "network" in reason
            or "pendiente" in reason.lower()
            or "retryable" in reason
            or es_secuencial_registrado(reason)
        )
        if factura.estado == EstadoFactura.RECHAZADA and not reintentable:
            if "sri_reception_network" not in reason and "sri_authorization_pending" not in reason:
                return factura
        empresa = await self.repository.obtener_empresa(empresa_id)
        punto = await self.repository.obtener_punto(punto_emision_id)
        if empresa is None or punto is None:
            return factura
        if es_secuencial_registrado(reason) or factura.estado == EstadoFactura.PENDIENTE_AUTORIZACION:
            recuperada = await _aplicar_respuesta_sri(
                self.repository,
                factura,
                empresa,
                punto,
                {
                    "errorCategory": "sri_sequential_registered" if es_secuencial_registrado(reason) else "sri_authorization_pending",
                    "status": "pending_authorization",
                    "accessKey": factura.clave_acceso,
                    "sriMessages": [{"mensaje": "ERROR SECUENCIAL REGISTRADO"}] if es_secuencial_registrado(reason) else [],
                    "result": {},
                },
                tenant,
                self.producto_repository,
                self.movimiento_repository,
            )
            if recuperada.estado == EstadoFactura.AUTORIZADA:
                return recuperada
            factura = recuperada
        if factura.clave_acceso and factura.estado in {EstadoFactura.PENDIENTE_AUTORIZACION, EstadoFactura.RECHAZADA}:
            clave, xml = await _consultar_claves_autorizadas(factura.clave_acceso)
            if clave and xml:
                return await _autorizar_factura(
                    self.repository, factura, empresa, punto, clave, xml, tenant, self.producto_repository, self.movimiento_repository
                )
        if factura.estado == EstadoFactura.RECHAZADA:
            alinear_fecha_emision_sri(factura)
            respuesta = await firmar_factura(factura, empresa, punto)
            return await _aplicar_respuesta_sri(
                self.repository, factura, empresa, punto, respuesta, tenant, self.producto_repository, self.movimiento_repository
            )
        return factura


class CancelarFacturaUseCase:
    def __init__(
        self,
        repository: SqlAlchemyFacturaRepository,
        movimiento_repository: SqlAlchemyMovimientoRepository,
    ) -> None:
        self.repository = repository
        self.movimiento_repository = movimiento_repository

    async def execute(self, factura_id: int, tenant: ContextoTenant, motivo: str) -> Factura:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        if factura.estado == EstadoFactura.CANCELADA:
            raise FacturaYaCancelada()
        if factura.estado == EstadoFactura.ENVIADA:
            raise FacturaNoCancelable("Espere la respuesta del SRI antes de cancelar")
        if factura.estado == EstadoFactura.AUTORIZADA:
            session = self.repository.session
            cuentas = CuentasPorCobrarFacturaAdaptador(session)
            if await cuentas.tiene_cobros(tenant, factura.id):
                raise FacturaNoCancelable("LA FACTURA TIENE COBROS VIGENTES: NO SE PUEDE ANULAR")
            await _revertir_salida_factura(factura, self.movimiento_repository, tenant, session, motivo)
            await cuentas.anular(tenant, factura.id)
        factura.estado = EstadoFactura.CANCELADA
        factura.motivo_anulacion = motivo
        factura.anulado_en = ahora_sri()
        factura.anulado_por = tenant.usuario_id
        # Una sola confirmación: reverso de inventario, cuotas ANULADAS y la factura quedan juntos.
        return await self.repository.guardar(factura)


def _movimiento_legado(movimiento, factura: Factura, tipo_texto: str, tipo: str) -> MovimientoFactura:
    """Movimiento de una factura anterior a fase 5 (sin origen; se identifica por su nota). Solo lectura."""
    origen = OrigenDocumento(
        tipo=tipo_texto,
        id=factura.id,
        numero=factura.numero,
        fecha=movimiento.creado_en.date() if movimiento.creado_en else None,
        tercero_nombre=factura.cliente_nombres,
        etiqueta_tercero="CLIENTE",
        usuario_nombre=movimiento.usuario_nombre,
        motivo=movimiento.motivo,
    )
    return MovimientoFactura(
        id=movimiento.id,
        codigo=movimiento.codigo,
        tipo=tipo,
        bodega_id=movimiento.bodega_id,
        bodega_nombre=movimiento.bodega_nombre,
        fecha=origen.fecha,
        descripcion=descripcion_trazabilidad(origen),
        usuario_nombre=movimiento.usuario_nombre,
        motivo=movimiento.motivo,
        movimiento_reversado_id=movimiento.movimiento_reversado_id,
        lineas=[(linea.producto_nombre, linea.cantidad) for linea in movimiento.lineas],
    )


class ObtenerDetalleFacturaUseCase:
    """Factura con sus secciones de rastro: salida, reverso, CxC, cobros aplicados y anulación.
    Si la factura no tiene salidas con origen, muestra las salidas legadas encontradas por nota (solo lectura)."""

    def __init__(self, repository: SqlAlchemyFacturaRepository, movimiento_repository: SqlAlchemyMovimientoRepository) -> None:
        self.repository = repository
        self.movimiento_repository = movimiento_repository

    async def _legadas(self, factura: Factura, tenant: ContextoTenant, nota: str, tipo_texto: str, tipo: str):
        encontrados = await self.movimiento_repository.listar_por_nota_prefijo(nota, tenant.empresa_id, tenant.punto_emision_id)
        return [_movimiento_legado(m, factura, tipo_texto, tipo) for m in encontrados]

    async def execute(self, factura_id: int, tenant: ContextoTenant) -> tuple[Factura, DetalleFactura]:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        session = self.repository.session
        movimientos = await InventarioFacturaAdaptador(session).movimientos(tenant, factura.id)
        salida = [m for m in movimientos if m.tipo == "SALIDA" and m.movimiento_reversado_id is None]
        reverso = [m for m in movimientos if m.movimiento_reversado_id is not None]
        if not salida:
            salida = [
                m for m in await self._legadas(factura, tenant, f"Factura: {factura.numero},", "SALIDA POR FACTURA", "SALIDA")
                if m.movimiento_reversado_id is None
            ]
        if not reverso:
            reverso = await self._legadas(
                factura, tenant,
                f"Reverso por cancelación de factura {factura.numero}",
                "REVERSO POR ANULACIÓN DE FACTURA", "INGRESO",
            )
        cuentas = CuentasPorCobrarFacturaAdaptador(session)
        detalle = DetalleFactura(
            salida=salida,
            reverso=reverso,
            cuotas=await cuentas.cuotas(tenant, factura.id),
            cobros=await cuentas.cobros(tenant, factura.id),
            anulado_por_nombre=(
                await self.repository.nombre_usuario(factura.anulado_por) if factura.anulado_por else None
            ),
        )
        return factura, detalle


class ReintentarAutomaticosUseCase:
    """REINTENTAR: vuelve a intentar la salida de inventario y/o las CxC que quedaron con error."""

    def __init__(
        self,
        repository: SqlAlchemyFacturaRepository,
        producto_repository: SqlAlchemyProductoRepository,
        movimiento_repository: SqlAlchemyMovimientoRepository,
    ) -> None:
        self.repository = repository
        self.producto_repository = producto_repository
        self.movimiento_repository = movimiento_repository

    async def execute(self, factura_id: int, tenant: ContextoTenant) -> Factura:
        factura = await self.repository.obtener(factura_id, tenant.empresa_id, tenant.punto_emision_id)
        if factura is None:
            raise FacturaNoEncontrada()
        if factura.estado != EstadoFactura.AUTORIZADA:
            raise FacturaNoEditable("SOLO SE REINTENTAN LOS PASOS DE FACTURAS AUTORIZADAS")
        if factura.error_inventario:
            await _paso_automatico(
                self.repository,
                factura,
                "error_inventario",
                lambda: _registrar_salida_factura(
                    factura, self.producto_repository, self.movimiento_repository, tenant, self.repository.session
                ),
            )
        if factura.error_cuentas_cobrar:
            await _paso_automatico(
                self.repository,
                factura,
                "error_cuentas_cobrar",
                lambda: _generar_cuentas_cobrar(self.repository, factura, tenant),
            )
        return await self.repository.obtener(factura.id, tenant.empresa_id, tenant.punto_emision_id) or factura


class VistaPreviaCronogramaUseCase:
    """Cronograma en vivo al registrar: mismo cálculo que al crear las cuotas en la CxC. No guarda nada."""

    def __init__(self, repository: SqlAlchemyFacturaRepository) -> None:
        self.repository = repository

    async def execute(self, command: GuardarFacturaCommand, tenant: ContextoTenant) -> CronogramaFactura:
        tipo = await _validar_tipo_credito(self.repository, command.tipo_receptor, command.tipo_credito_id, tenant)
        tipo_id = tipo.id if tipo else None
        items = _items_desde_comando(command.items)
        if not items or command.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL:
            return CronogramaFactura(total=Decimal("0"), tipo_credito_id=tipo_id, cuotas=[])
        factura = Factura(
            id=None,
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            usuario_id=tenant.usuario_id,
            numero="",
            tipo_receptor=command.tipo_receptor,
            estado=EstadoFactura.BORRADOR,
            fecha_emision=command.fecha_emision,
        )
        factura.items = items
        factura.recalcular()
        if factura.total <= 0:
            return CronogramaFactura(total=factura.total, tipo_credito_id=tipo_id, cuotas=[])
        cuotas, periodicidad = (tipo.cuotas, tipo.periodicidad) if tipo else (1, MENSUAL)
        cronograma = construir_cronograma(factura.total, cuotas, command.fecha_pago or command.fecha_emision, periodicidad)
        return CronogramaFactura(
            total=factura.total,
            tipo_credito_id=tipo_id,
            cuotas=[
                CronogramaCuota(numero_cuota=c.numero, fecha_vencimiento=c.fecha_vencimiento, monto=c.monto)
                for c in cronograma
            ],
        )
