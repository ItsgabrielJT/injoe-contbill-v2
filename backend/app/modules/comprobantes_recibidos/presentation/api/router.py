"""Endpoints de comprobantes recibidos. Prefijo /api/v1/comprobantes-recibidos. Solo JWT (tenant por el token).

Las rutas estáticas van antes de /{comprobante_id}.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.modules.comprobantes_recibidos.application import consultas
from app.modules.comprobantes_recibidos.application.carga import (
    MAX_ARCHIVOS_XML,
    MAX_BYTES_XML,
    MAX_CLAVES,
    CasoCarga,
    crear_job_txt,
)
from app.modules.comprobantes_recibidos.application.ciclo import CasoCiclo
from app.modules.comprobantes_recibidos.application.dto import ContextoCarga, FilaRegistroProveedor
from app.modules.comprobantes_recibidos.application.homologacion import CasoHomologacion
from app.modules.comprobantes_recibidos.domain.exceptions import (
    ArchivoSuperaLimite,
    JobNoEncontrado,
    LimiteExcedido,
    TxtInvalido,
)
from app.modules.comprobantes_recibidos.domain.txt import MAX_TXT_BYTES
from app.modules.comprobantes_recibidos.infrastructure.job_runner import obtener_ejecutor
from app.modules.comprobantes_recibidos.presentation.api.cuota import verificar_cuota
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import (
    FiltrosListado,
    RepositorioComprobantes,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio_jobs import RepositorioJobs
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import SriAuthorizationClient
from app.modules.comprobantes_recibidos.presentation.api.schemas import (
    ActualizadosOut,
    ClaveAccesoIn,
    ComprobanteDetalleOut,
    EmisorNoRegistradoOut,
    EnviarComprasIn,
    EnviarComprasOut,
    EstadoComprobante,
    EventosOut,
    HomologacionIn,
    HomologacionLoteIn,
    IdOut,
    JobImportacionOut,
    ListaComprobantesOut,
    RegistroProveedoresIn,
    RegistroProveedoresOut,
    ResultadoCargaOut,
    ResultadoEnvioOut,
    ResultadoRegistroOut,
    ResultadosCargaOut,
    detalle_out,
    evento_out,
    job_out,
    lista_item,
)
from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.presentation.api.dependencies import get_tenant

router = APIRouter(prefix="/comprobantes-recibidos", tags=["comprobantes-recibidos"])

TenantDep = Annotated[ContextoTenant, Depends(get_tenant)]
SesionDep = Annotated[AsyncSession, Depends(get_db_session)]


def _cliente_sri() -> SriAuthorizationClient:
    return SriAuthorizationClient(settings.SRI_AUTHORIZATION_URL)


async def _contexto(session: AsyncSession, tenant: ContextoTenant) -> ContextoCarga:
    ruc = await RepositorioComprobantes(session).empresa_ruc(tenant.empresa_id)
    return ContextoCarga(tenant=tenant, ruc_empresa=ruc)


async def _detalle(session: AsyncSession, tenant: ContextoTenant, comprobante_id: int) -> ComprobanteDetalleOut:
    return detalle_out(await consultas.detalle(session, tenant, comprobante_id))


# ---------- carga ----------


@router.post("/importar/txt", status_code=202, response_model=IdOut)
async def importar_txt(archivo: Annotated[UploadFile, File(alias="file")], tenant: TenantDep, session: SesionDep) -> IdOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "importar_txt")
    nombre = archivo.filename or "comprobantes.txt"
    if not nombre.lower().endswith(".txt"):
        raise TxtInvalido()
    data = await archivo.read(MAX_TXT_BYTES + 1)
    if len(data) > MAX_TXT_BYTES:
        raise ArchivoSuperaLimite()
    ctx = await _contexto(session, tenant)
    ejecutor = obtener_ejecutor()
    ejecutor.reservar(tenant.empresa_id)
    try:
        job_id = await crear_job_txt(session, ctx, nombre, data)
    except Exception:
        ejecutor.liberar(tenant.empresa_id)
        raise
    ejecutor.iniciar(job_id, tenant.empresa_id)
    return IdOut(id=job_id)


@router.post("/importar/xml", status_code=201, response_model=ResultadosCargaOut)
async def importar_xml(
    files: Annotated[list[UploadFile], File(...)], tenant: TenantDep, session: SesionDep
) -> ResultadosCargaOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "importar_xml")
    if len(files) > MAX_ARCHIVOS_XML:
        raise LimiteExcedido(f"Máximo {MAX_ARCHIVOS_XML} archivos XML por solicitud")
    archivos = [(f.filename or "", await f.read(MAX_BYTES_XML + 1)) for f in files]
    ctx = await _contexto(session, tenant)
    resultados = await CasoCarga(session, _cliente_sri()).cargar_xmls(ctx, archivos)
    return ResultadosCargaOut(
        resultados=[ResultadoCargaOut(referencia=n, estado=r.estado, motivo=r.motivo, id=r.id) for n, r in resultados]
    )


@router.post("/importar/clave-acceso", status_code=201, response_model=ResultadosCargaOut)
async def importar_claves(cuerpo: ClaveAccesoIn, tenant: TenantDep, session: SesionDep) -> ResultadosCargaOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "importar_claves")
    if len(cuerpo.claves_acceso) > MAX_CLAVES:
        raise LimiteExcedido(f"Máximo {MAX_CLAVES} claves de acceso por solicitud")
    ctx = await _contexto(session, tenant)
    resultados = await CasoCarga(session, _cliente_sri()).cargar_claves(ctx, cuerpo.claves_acceso)
    return ResultadosCargaOut(
        resultados=[ResultadoCargaOut(referencia=c, estado=r.estado, motivo=r.motivo, id=r.id) for c, r in resultados]
    )


# ---------- jobs de carga TXT ----------


@router.get("/jobs-importacion", response_model=list[JobImportacionOut])
async def listar_jobs(tenant: TenantDep, session: SesionDep) -> list[JobImportacionOut]:
    jobs = await consultas.jobs_activos(session, tenant)
    return [job_out(j, []) for j in jobs]


@router.get("/jobs-importacion/{job_id}", response_model=JobImportacionOut)
async def obtener_job(job_id: int, tenant: TenantDep, session: SesionDep) -> JobImportacionOut:
    job, errores = await consultas.job(session, tenant, job_id)
    return job_out(job, errores)


@router.post("/jobs-importacion/{job_id}/reintentar-fallidos", status_code=202, response_model=IdOut)
async def reintentar_fallidos(job_id: int, tenant: TenantDep, session: SesionDep) -> IdOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "reintentar")
    jobs = RepositorioJobs(session)
    job = await jobs.obtener(tenant.empresa_id, tenant.punto_emision_id, job_id)
    if job is None:
        raise JobNoEncontrado()
    ejecutor = obtener_ejecutor()
    ejecutor.reservar(tenant.empresa_id)
    try:
        await jobs.reintentar_errores(job.id)
        job.estado = "PENDIENTE"
        job.finalizado_en = None
        await jobs.refrescar_contadores(job)
        await session.commit()
    except Exception:
        await session.rollback()
        ejecutor.liberar(tenant.empresa_id)
        raise
    ejecutor.iniciar(job.id, tenant.empresa_id)
    return IdOut(id=job.id)


# ---------- proveedores y envío ----------


@router.get("/proveedores-no-registrados", response_model=list[EmisorNoRegistradoOut])
async def proveedores_no_registrados(tenant: TenantDep, session: SesionDep) -> list[dict]:
    return await consultas.emisores_no_registrados(session, tenant)


@router.post("/proveedores/registro-lote", status_code=201, response_model=RegistroProveedoresOut)
async def registro_proveedores_lote(cuerpo: RegistroProveedoresIn, tenant: TenantDep, session: SesionDep) -> RegistroProveedoresOut:
    filas = [
        FilaRegistroProveedor(
            identificacion=p.identificacion.strip(),
            tipo_persona=p.tipo_persona,
            nombres=p.nombres.strip(),
            razon_social=p.razon_social,
            direccion=p.direccion,
            telefono=p.telefono,
            correo=p.correo,
            grupo_proveedor_id=p.grupo_proveedor_id,
            activo=p.activo,
        )
        for p in cuerpo.proveedores
    ]
    resultados = await CasoCiclo(session).registrar_proveedores(tenant, filas)
    return RegistroProveedoresOut(
        resultados=[ResultadoRegistroOut(clave=r.id, ok=r.ok, motivo=r.motivo) for r in resultados]
    )


@router.post("/enviar-compras", response_model=EnviarComprasOut)
async def enviar_compras(cuerpo: EnviarComprasIn, tenant: TenantDep, session: SesionDep) -> EnviarComprasOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "enviar_compras")
    resultados = await CasoCiclo(session).enviar_compras(tenant, cuerpo.comprobante_ids)
    return EnviarComprasOut(resultados=[ResultadoEnvioOut(id=r.id, ok=r.ok, motivo=r.motivo) for r in resultados])


# ---------- auditoría y homologación en lote ----------


@router.get("/eventos", response_model=EventosOut)
async def listar_eventos(
    tenant: TenantDep,
    session: SesionDep,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
) -> EventosOut:
    filas, total = await consultas.eventos(
        session, tenant, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, page=page, size=size
    )
    return EventosOut(
        items=[evento_out(evento, nombre) for evento, nombre in filas],
        total=total,
        page=page,
        size=size,
    )


@router.post("/homologaciones/lote", response_model=ActualizadosOut)
async def homologar_lote(cuerpo: HomologacionLoteIn, tenant: TenantDep, session: SesionDep) -> ActualizadosOut:
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "homologacion_lote")
    actualizados = await CasoHomologacion(session).lote(tenant, cuerpo.a_filas())
    return ActualizadosOut(actualizados=actualizados)


# ---------- listado y detalle ----------


@router.get("/", response_model=ListaComprobantesOut)
async def listar_comprobantes(
    tenant: TenantDep,
    session: SesionDep,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    estado: EstadoComprobante | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
) -> ListaComprobantesOut:
    filtros = FiltrosListado(fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, estado=estado, q=q, page=page, size=size)
    filas, total = await consultas.listar(session, tenant, filtros)
    return ListaComprobantesOut(items=[lista_item(f) for f in filas], total=total, page=page, size=size)


@router.get("/{comprobante_id}", response_model=ComprobanteDetalleOut)
async def obtener_comprobante(comprobante_id: int, tenant: TenantDep, session: SesionDep) -> ComprobanteDetalleOut:
    return await _detalle(session, tenant, comprobante_id)


@router.delete("/{comprobante_id}", status_code=204)
async def eliminar_comprobante(comprobante_id: int, tenant: TenantDep, session: SesionDep) -> Response:
    await CasoCiclo(session).eliminar(tenant, comprobante_id)
    return Response(status_code=204)


@router.post("/{comprobante_id}/reconsultar-xml", response_model=ComprobanteDetalleOut)
async def reconsultar_xml(comprobante_id: int, tenant: TenantDep, session: SesionDep) -> ComprobanteDetalleOut:
    ctx = await _contexto(session, tenant)
    verificar_cuota(tenant.empresa_id, tenant.usuario_id, "reconsultar")
    await CasoCarga(session, _cliente_sri()).reconsultar_xml(ctx, comprobante_id)
    return await _detalle(session, tenant, comprobante_id)


@router.put("/{comprobante_id}/items/{item_id}/homologacion", response_model=ComprobanteDetalleOut)
async def homologar_item(
    comprobante_id: int, item_id: int, cuerpo: HomologacionIn, tenant: TenantDep, session: SesionDep
) -> ComprobanteDetalleOut:
    await CasoHomologacion(session).homologar(tenant, comprobante_id, item_id, cuerpo.a_comando())
    return await _detalle(session, tenant, comprobante_id)


@router.delete("/{comprobante_id}/items/{item_id}/homologacion", status_code=204)
async def deshacer_homologacion(comprobante_id: int, item_id: int, tenant: TenantDep, session: SesionDep) -> Response:
    await CasoHomologacion(session).deshacer(tenant, comprobante_id, item_id)
    return Response(status_code=204)
