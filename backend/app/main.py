from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from contextlib import asynccontextmanager

from app.modules.acceso.presentation.api.router import router as auth_router
from app.modules.acceso.presentation.api.router import usuarios_router
from app.modules.configuracion.domain.exceptions import (
    DatosEmpresaInvalidos,
    EmpresaNoEncontrada,
    PuntoDuplicado,
    PuntoEnUso,
    PuntoNoEncontrado,
)
from app.modules.catalogos.domain.exceptions import (
    DatosInvalidos,
    ReferenciaInvalida,
    RegistroDuplicado,
    RegistroEnUso,
    RegistroNoEncontrado,
)
from app.modules.catalogos.infrastructure.persistence import models as catalogos_models  # noqa: F401
from app.modules.catalogos.presentation.api.geo_router import geo_router
from app.modules.catalogos.presentation.api.router import (
    bancos_router,
    cuentas_bancarias_router,
    formas_pago_catalogo_router,
    grupos_proveedor_router,
    sustentos_router,
    tipos_credito_router,
    tipos_retencion_router,
)
from app.modules.compras.domain.exceptions import (
    ArchivoExcedeLimite,
    ArchivoNoSoportado,
    ComprobanteNoCoincide,
    CompraNoEditable,
    CompraNoEliminable,
    CompraConAbonos,
    CompraNoAnulable,
    CompraNoEncontrada,
    CompraNoProcesable,
    HomologacionNoEncontrada,
    NumeroDuplicado,
    ProveedorRequerido,
    RideIlegible,
    XmlInseguro,
    XmlInvalido,
)
from app.modules.compras.presentation.api.router import router as compras_router
from app.modules.comprobantes_recibidos.infrastructure.job_runner import detener_jobs, reanudar_jobs
from app.modules.comprobantes_recibidos.infrastructure.persistence import models as comprobantes_recibidos_models  # noqa: F401
from app.modules.comprobantes_recibidos.presentation.api.errors import registrar_errores as registrar_errores_comprobantes
from app.modules.comprobantes_recibidos.presentation.api.router import router as comprobantes_recibidos_router
from app.modules.comprobantes_recibidos.presentation.api.limite_body import LimiteBodyComprobantes
from app.modules.configuracion.presentation.api.router import configuracion_router, empresa_router, puntos_router
from app.modules.facturacion.domain.exceptions import (
    BodegaRequerida,
    CertificadoNoConfigurado,
    EnvioSriFallido,
    FacturaNoCancelable,
    FacturaNoEditable,
    FacturaNoEncontrada,
    FacturaSinItems,
    FacturaYaCancelada,
    FormaPagoNoEncontrada,
    ReceptorInvalido,
    TipoCreditoInvalido,
)
from app.modules.facturacion.infrastructure.persistence import models as facturacion_models  # noqa: F401
from app.modules.facturacion.infrastructure.scheduler import detener_scheduler, iniciar_scheduler
from app.modules.facturacion.presentation.api.router import facturas_router, formas_pago_router, formas_pago_sri_router
from app.modules.clientes.domain.exceptions import (
    ClienteNoEncontrado,
    CorreoRequerido,
    IdentificacionDuplicada,
    IdentificacionInvalida,
    NombresRequeridos,
)
from app.modules.clientes.infrastructure.persistence import models as clientes_models  # noqa: F401
from app.modules.clientes.presentation.api.router import clientes_router
from app.modules.identidad.infrastructure.persistence import models as identidad_models  # noqa: F401
from app.modules.servicios.domain.exceptions import (
    CodigoDuplicado,
    CodigoInvalido,
    DescripcionExcedida,
    NombreRequerido,
    PesoInvalido,
    PrecioInvalido,
    ServicioNoEncontrado,
    TipoImpuestoRequerido,
)
from app.modules.inventario.domain.exceptions import (
    BodegaDestinoRequerida,
    BodegaInactiva,
    BodegaNoEncontrada,
    CantidadInvalida,
    CategoriaInactiva,
    CategoriaNoEncontrada,
    CategoriaRequerida,
    CodigoBarrasDuplicado,
    CodigoBarrasInvalido,
    CodigoDuplicado as InventarioCodigoDuplicado,
    CodigoRequerido,
    ItemsRequeridos,
    MovimientoNoEncontrado,
    NombreDuplicado,
    NombreRequerido as InventarioNombreRequerido,
    PrecioInvalido as InventarioPrecioInvalido,
    ProductoNoEncontrado,
    RecursoEnUso,
    ProductoSinInventario,
    StockInsuficiente,
    TipoAjusteRequerido,
    TipoImpuestoRequerido as InventarioTipoImpuestoRequerido,
)
from app.modules.inventario.infrastructure.persistence import models as inventario_models  # noqa: F401
from app.modules.inventario.presentation.api.router import (
    bodegas_router,
    categorias_router,
    movimientos_router,
    productos_router,
)
from app.modules.proveedores.domain.exceptions import (
    IdentificacionDuplicada as ProveedorIdentificacionDuplicada,
    IdentificacionInvalida as ProveedorIdentificacionInvalida,
    GrupoProveedorInvalido,
    IdentificacionRequerida,
    NombreRequerido as ProveedorNombreRequerido,
    PrecioCompraInvalido,
    ProveedorNoEncontrado,
    RecursoEnUso as ProveedorEnUso,
    RelacionDuplicada,
    RelacionNoEncontrada,
)
from app.modules.proveedores.infrastructure.persistence import models as proveedores_models  # noqa: F401
from app.modules.proveedores.presentation.api.router import (
    producto_precios_router,
    proveedores_router,
    servicio_precios_router,
)
from app.modules.servicios.infrastructure.persistence import models as servicios_models  # noqa: F401
from app.modules.servicios.presentation.api.router import servicios_router
from app.modules.cuentas_por_pagar.domain.exceptions import (
    CuotaNoEncontrada,
    DocumentoNoEditable,
    DocumentoNoEncontrado,
    ExportacionExcedeLimite,
    ProveedorNoEncontrado as CxpProveedorNoEncontrado,
    TieneAbonos,
)
from app.modules.cuentas_por_pagar.infrastructure.persistence import models as cuentas_por_pagar_models  # noqa: F401
from app.modules.cuentas_por_pagar.presentation.api.router import router as cuentas_por_pagar_router
from app.modules.cuentas_por_cobrar.domain.exceptions import (
    ClienteNoEncontrado as CxcClienteNoEncontrado,
    CuotaNoEncontrada as CxcCuotaNoEncontrada,
    DocumentoNoEditable as CxcDocumentoNoEditable,
    DocumentoNoEncontrado as CxcDocumentoNoEncontrado,
    ExportacionExcedeLimite as CxcExportacionExcedeLimite,
    TieneCobros,
)
from app.modules.cuentas_por_cobrar.infrastructure.persistence import models as cuentas_por_cobrar_models_cxc  # noqa: F401
from app.modules.cuentas_por_cobrar.presentation.api.router import router as cuentas_por_cobrar_router
from app.modules.pagos.domain.exceptions import (
    PagoDocumentoDuplicado,
    PagoGuardadoConflicto,
    PagoNoAnulable,
    PagoNoEncontrado,
    PagoProveedorNoEncontrado,
)
from app.modules.pagos.infrastructure.persistence import models as pagos_models  # noqa: F401
from app.modules.pagos.presentation.api.router import router as pagos_router
from app.modules.cobros.domain.exceptions import (
    CobroDocumentoDuplicado,
    CobroGuardadoConflicto,
    CobroClienteNoEncontrado,
    CobroNoAnulable,
    CobroNoEncontrado,
)
from app.modules.cobros.infrastructure.persistence import models as cobros_models  # noqa: F401
from app.modules.cobros.presentation.api.router import router as cobros_router
from app.modules.notas_venta_compra.domain.exceptions import (
    NotaAutorizacionInvalida,
    NotaConAbonos,
    NotaFechaFutura,
    NotaFechaRequerida,
    NotaFiltroInvalido,
    NotaItemNoIngresable,
    NotaLineasInvalidas,
    NotaMotivoRequerido,
    NotaNoAnulable,
    NotaNoEditable,
    NotaNoEliminable,
    NotaNoEncontrada,
    NotaNoProcesable,
    NotaNumeroDuplicado,
    NotaNumeroInvalido,
    NotaReferenciaInvalida,
)
from app.modules.notas_venta_compra.infrastructure.persistence import models as notas_venta_compra_models  # noqa: F401
from app.modules.notas_venta_compra.presentation.api.router import router as notas_venta_compra_router
from app.modules.notas_credito_proveedor.domain.exceptions import (
    NcAutorizacionInvalida,
    NcBodegaRequerida,
    NcCantidadExcedida,
    NcCompraAnulada,
    NcCompraNoProcesada,
    NcCuotaAnulada,
    NcFechaFutura,
    NcFechaRequerida,
    NcFiltroInvalido,
    NcLineasInvalidas,
    NcMotivoRequerido,
    NcNoAnulable,
    NcNoEditable,
    NcNoEliminable,
    NcNoEncontrada,
    NcNoProcesable,
    NcNoReasignable,
    NcNumeroDuplicado,
    NcNumeroInvalido,
    NcReasignacionInvalida,
    NcReferenciaInvalida,
    NcTipoInvalido,
    NcTotalExcedeSaldo,
)
from app.modules.notas_credito_proveedor.infrastructure.persistence import models as notas_credito_models  # noqa: F401
from app.modules.notas_credito_proveedor.presentation.api.router import router as notas_credito_proveedor_router
from app.modules.resumen_cartera.presentation.api.router import router as resumen_cartera_router
from app.shared.domain.cuotas import CuotaPagadaBloqueada
from app.shared.domain.exceptions import (
    CredencialesInvalidas,
    ErrorDeDominio,
    PuntoNoAutorizado,
    SesionSinContexto,
    SinPuntosEmision,
    TokenInvalido,
    UsuarioInactivo,
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    iniciar_scheduler()
    await reanudar_jobs()
    yield
    await detener_jobs()
    detener_scheduler()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CODIGOS_HTTP = {
    CredencialesInvalidas: 401,
    TokenInvalido: 401,
    UsuarioInactivo: 403,
    SinPuntosEmision: 403,
    PuntoNoAutorizado: 403,
    SesionSinContexto: 403,
    ClienteNoEncontrado: 404,
    IdentificacionDuplicada: 409,
    IdentificacionInvalida: 400,
    CorreoRequerido: 400,
    NombresRequeridos: 400,
    ServicioNoEncontrado: 404,
    CodigoDuplicado: 409,
    NombreRequerido: 400,
    PrecioInvalido: 400,
    TipoImpuestoRequerido: 400,
    CodigoInvalido: 400,
    DescripcionExcedida: 400,
    PesoInvalido: 400,
    CategoriaNoEncontrada: 404,
    BodegaNoEncontrada: 404,
    ProductoNoEncontrado: 404,
    MovimientoNoEncontrado: 404,
    InventarioCodigoDuplicado: 409,
    CodigoBarrasDuplicado: 409,
    NombreDuplicado: 409,
    RecursoEnUso: 409,
    StockInsuficiente: 409,
    InventarioNombreRequerido: 400,
    CodigoRequerido: 400,
    CodigoBarrasInvalido: 400,
    InventarioPrecioInvalido: 400,
    InventarioTipoImpuestoRequerido: 400,
    CategoriaRequerida: 400,
    CategoriaInactiva: 400,
    BodegaInactiva: 400,
    CantidadInvalida: 400,
    BodegaDestinoRequerida: 400,
    TipoAjusteRequerido: 400,
    ItemsRequeridos: 400,
    ProductoSinInventario: 400,
    ProveedorNoEncontrado: 404,
    ProveedorIdentificacionDuplicada: 409,
    ProveedorIdentificacionInvalida: 400,
    IdentificacionRequerida: 400,
    ProveedorNombreRequerido: 400,
    PrecioCompraInvalido: 400,
    RelacionNoEncontrada: 404,
    RelacionDuplicada: 409,
    ProveedorEnUso: 409,
    EmpresaNoEncontrada: 404,
    PuntoNoEncontrado: 404,
    PuntoDuplicado: 409,
    PuntoEnUso: 409,
    DatosEmpresaInvalidos: 400,
    FacturaNoEncontrada: 404,
    FacturaNoEditable: 409,
    FacturaYaCancelada: 409,
    FacturaNoCancelable: 409,
    FacturaSinItems: 400,
    CertificadoNoConfigurado: 400,
    ReceptorInvalido: 400,
    FormaPagoNoEncontrada: 404,
    BodegaRequerida: 400,
    EnvioSriFallido: 502,
    GrupoProveedorInvalido: 400,
    RegistroNoEncontrado: 404,
    RegistroDuplicado: 409,
    RegistroEnUso: 409,
    DatosInvalidos: 400,
    ReferenciaInvalida: 400,
    CompraNoEncontrada: 404,
    ArchivoNoSoportado: 415,
    ArchivoExcedeLimite: 413,
    XmlInseguro: 400,
    XmlInvalido: 400,
    RideIlegible: 400,
    ComprobanteNoCoincide: 400,
    ProveedorRequerido: 400,
    HomologacionNoEncontrada: 404,
    CompraNoEditable: 409,
    CompraNoProcesable: 409,
    CompraNoEliminable: 409,
    NumeroDuplicado: 409,
    CompraNoAnulable: 409,
    CompraConAbonos: 409,
    DocumentoNoEncontrado: 404,
    DocumentoNoEditable: 409,
    CuotaNoEncontrada: 404,
    CxpProveedorNoEncontrado: 404,
    TieneAbonos: 409,
    ExportacionExcedeLimite: 400,
    CuotaPagadaBloqueada: 409,
    PagoNoEncontrado: 404,
    PagoProveedorNoEncontrado: 404,
    PagoNoAnulable: 409,
    PagoDocumentoDuplicado: 409,
    PagoGuardadoConflicto: 409,
    CobroNoEncontrado: 404,
    CobroClienteNoEncontrado: 404,
    CobroNoAnulable: 409,
    CobroDocumentoDuplicado: 409,
    CobroGuardadoConflicto: 409,
    TipoCreditoInvalido: 400,
    CxcClienteNoEncontrado: 404,
    CxcCuotaNoEncontrada: 404,
    CxcDocumentoNoEncontrado: 404,
    CxcDocumentoNoEditable: 409,
    CxcExportacionExcedeLimite: 400,
    TieneCobros: 409,
    NotaNoEncontrada: 404,
    NotaNoEditable: 409,
    NotaNoProcesable: 409,
    NotaNoEliminable: 409,
    NotaNumeroInvalido: 400,
    NotaNumeroDuplicado: 409,
    NotaAutorizacionInvalida: 400,
    NotaFechaRequerida: 400,
    NotaFechaFutura: 400,
    NotaLineasInvalidas: 400,
    NotaReferenciaInvalida: 400,
    NotaMotivoRequerido: 400,
    NotaFiltroInvalido: 400,
    NotaNoAnulable: 409,
    NotaConAbonos: 409,
    NotaItemNoIngresable: 409,
    NcNoEncontrada: 404,
    NcNoEditable: 409,
    NcNoProcesable: 409,
    NcNoEliminable: 409,
    NcNoAnulable: 409,
    NcNoReasignable: 409,
    NcCompraNoProcesada: 409,
    NcCompraAnulada: 409,
    NcCuotaAnulada: 409,
    NcNumeroInvalido: 400,
    NcNumeroDuplicado: 409,
    NcAutorizacionInvalida: 400,
    NcFechaRequerida: 400,
    NcFechaFutura: 400,
    NcTipoInvalido: 400,
    NcLineasInvalidas: 400,
    NcCantidadExcedida: 400,
    NcTotalExcedeSaldo: 409,
    NcBodegaRequerida: 400,
    NcReasignacionInvalida: 400,
    NcReferenciaInvalida: 400,
    NcMotivoRequerido: 400,
    NcFiltroInvalido: 400,
}


@app.exception_handler(ErrorDeDominio)
async def manejar_error_dominio(_request: Request, exc: ErrorDeDominio) -> JSONResponse:
    return JSONResponse(
        status_code=CODIGOS_HTTP.get(type(exc), 400),
        content={"detail": exc.mensaje},
    )


app.add_middleware(LimiteBodyComprobantes)
registrar_errores_comprobantes(app)

app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(clientes_router, prefix=settings.API_V1_STR)
app.include_router(servicios_router, prefix=settings.API_V1_STR)
app.include_router(categorias_router, prefix=settings.API_V1_STR)
app.include_router(bodegas_router, prefix=settings.API_V1_STR)
app.include_router(productos_router, prefix=settings.API_V1_STR)
app.include_router(movimientos_router, prefix=settings.API_V1_STR)
app.include_router(proveedores_router, prefix=settings.API_V1_STR)
app.include_router(producto_precios_router, prefix=settings.API_V1_STR)
app.include_router(servicio_precios_router, prefix=settings.API_V1_STR)
app.include_router(usuarios_router, prefix=settings.API_V1_STR)
app.include_router(empresa_router, prefix=settings.API_V1_STR)
app.include_router(puntos_router, prefix=settings.API_V1_STR)
app.include_router(facturas_router, prefix=settings.API_V1_STR)
app.include_router(formas_pago_router, prefix=settings.API_V1_STR)
app.include_router(formas_pago_sri_router, prefix=settings.API_V1_STR)
app.include_router(tipos_credito_router, prefix=settings.API_V1_STR)
app.include_router(grupos_proveedor_router, prefix=settings.API_V1_STR)
app.include_router(bancos_router, prefix=settings.API_V1_STR)
app.include_router(cuentas_bancarias_router, prefix=settings.API_V1_STR)
app.include_router(tipos_retencion_router, prefix=settings.API_V1_STR)
app.include_router(formas_pago_catalogo_router, prefix=settings.API_V1_STR)
app.include_router(geo_router, prefix=settings.API_V1_STR)
app.include_router(sustentos_router, prefix=settings.API_V1_STR)
app.include_router(configuracion_router, prefix=settings.API_V1_STR)
app.include_router(compras_router, prefix=settings.API_V1_STR)
app.include_router(cuentas_por_pagar_router, prefix=settings.API_V1_STR)
app.include_router(pagos_router, prefix=settings.API_V1_STR)
app.include_router(cuentas_por_cobrar_router, prefix=settings.API_V1_STR)
app.include_router(cobros_router, prefix=settings.API_V1_STR)
app.include_router(notas_venta_compra_router, prefix=settings.API_V1_STR)
app.include_router(notas_credito_proveedor_router, prefix=settings.API_V1_STR)
app.include_router(resumen_cartera_router, prefix=settings.API_V1_STR)
app.include_router(comprobantes_recibidos_router, prefix=settings.API_V1_STR)


@app.get("/salud")
async def salud() -> dict[str, str]:
    return {"estado": "ok", "servicio": settings.APP_NAME}
