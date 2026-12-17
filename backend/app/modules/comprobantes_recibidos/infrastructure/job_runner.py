"""Ejecución en segundo plano de los jobs de carga TXT (asyncio, sin cola externa). Cada tarea abre sus propias sesiones.

Reglas:
- Un único runner por proceso. Máximo un job en curso por empresa: `reservar` (409) antes de crear o reintentar.
  La base de datos también lo garantiza con un índice único parcial sobre (empresa_id) de jobs activos.
- Cada línea se reclama con un UPDATE condicional (claim atómico) y se confirma antes de consultar el SRI.
  El resultado solo se escribe si la línea sigue PENDIENTE.
- La consulta al SRI no retiene conexión de BD (transacción cerrada antes de la llamada).
- Concurrencia: como máximo 2 consultas al SRI por job (semáforo propio) y 4 en vuelo por proceso (global),
  para que las cargas XML y por clave de otras empresas no se queden sin turno.
- Si un job falla de forma no controlada, se cierra: sus líneas PENDIENTE pasan a ERROR y se registra en el log.
- Al terminar el job de una empresa se arranca el siguiente PENDIENTE de esa empresa.
- Al arrancar la app se reanudan los jobs PENDIENTE o EN_CURSO; solo se procesan sus líneas PENDIENTE.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable
from typing import Any

from app.core.config import settings
from app.core.database import SessionLocal
from app.modules.comprobantes_recibidos.application.carga import MOTIVO_SRI, CasoCarga, leer_factura
from app.modules.comprobantes_recibidos.application.dto import ContextoCarga
from app.modules.comprobantes_recibidos.domain.exceptions import CargaEnCurso, ComprobanteRecibidoError, YaCreada
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import RepositorioComprobantes
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio_jobs import RepositorioJobs
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import (
    SriAuthorizationClient,
    consultar_sri_limitado,
)
from app.modules.compras.application.dto import ContextoTenant
from app.shared.infrastructure.reloj import ahora as ahora_ecuador

logger = logging.getLogger(__name__)
CARRILES_POR_JOB = 4
CONSULTAS_SRI_POR_JOB = 2
MOTIVO_INESPERADO = "Error inesperado al procesar la línea"
MOTIVO_JOB_FALLIDO = "Error inesperado al procesar el job"

FabricaSesion = Callable[[], Any]
_consultar_sri = consultar_sri_limitado


class EjecutorJobs:
    def __init__(self, fabrica: FabricaSesion, cliente: SriAuthorizationClient) -> None:
        self._fabrica = fabrica
        self._cliente = cliente
        self._tareas: dict[int, asyncio.Task] = {}
        self._empresas: dict[int, int] = {}  # empresa_id -> job_id (0 = reservada, aún sin job)
        self._drenajes: set[asyncio.Task] = set()
        self._semaforos_job: dict[int, asyncio.Semaphore] = {}
        self._cerrando = False

    # ---------- reservas ----------

    def reservar(self, empresa_id: int) -> None:
        if empresa_id in self._empresas:
            raise CargaEnCurso()
        self._empresas[empresa_id] = 0

    def liberar(self, empresa_id: int) -> None:
        if self._empresas.get(empresa_id) == 0:
            self._empresas.pop(empresa_id, None)

    def iniciar(self, job_id: int, empresa_id: int) -> None:
        """Lanza el procesamiento del job. Debe llamarse tras `reservar`."""
        self._empresas[empresa_id] = job_id
        tarea = asyncio.create_task(self._ejecutar(job_id), name=f"comprobantes-recibidos-job-{job_id}")
        self._tareas[job_id] = tarea
        tarea.add_done_callback(lambda t, j=job_id, e=empresa_id: self._terminado(j, e, t))

    async def reanudar(self, jobs: list[tuple[int, int]]) -> None:
        """Reanuda (job_id, empresa_id). Una sola carga por empresa; el resto entra en cola al terminar."""
        for job_id, empresa_id in jobs:
            if empresa_id in self._empresas:
                continue
            self.reservar(empresa_id)
            self.iniciar(job_id, empresa_id)

    async def cerrar(self) -> None:
        self._cerrando = True
        tareas = [t for t in (*self._tareas.values(), *self._drenajes) if not t.done()]
        for tarea in tareas:
            tarea.cancel()
        if tareas:
            await asyncio.gather(*tareas, return_exceptions=True)
        self._tareas.clear()
        self._drenajes.clear()
        self._empresas.clear()

    # ---------- ciclo del job ----------

    def _terminado(self, job_id: int, empresa_id: int, tarea: asyncio.Task) -> None:
        self._tareas.pop(job_id, None)
        if self._empresas.get(empresa_id) == job_id:
            self._empresas.pop(empresa_id, None)
        if not self._cerrando:
            drenaje = asyncio.get_running_loop().create_task(self._arrancar_siguiente(empresa_id))
            self._drenajes.add(drenaje)
            drenaje.add_done_callback(self._drenajes.discard)

    async def _arrancar_siguiente(self, empresa_id: int) -> None:
        if empresa_id in self._empresas:
            return
        async with self._fabrica() as sesion:
            job_id = await RepositorioJobs(sesion).siguiente_pendiente(empresa_id)
        if job_id is None:
            return
        try:
            self.reservar(empresa_id)
        except CargaEnCurso:
            return
        self.iniciar(job_id, empresa_id)

    def _semaforo_job(self, job_id: int) -> asyncio.Semaphore:
        return self._semaforos_job.setdefault(job_id, asyncio.Semaphore(CONSULTAS_SRI_POR_JOB))

    async def _ejecutar(self, job_id: int) -> None:
        try:
            await self._ejecutar_job(job_id)
        except Exception:
            logger.exception("El job %s de comprobantes recibidos terminó con error no controlado", job_id)
            await self._cerrar_job_fallido(job_id)
        finally:
            self._semaforos_job.pop(job_id, None)

    async def _ejecutar_job(self, job_id: int) -> None:
        async with self._fabrica() as sesion:
            jobs = RepositorioJobs(sesion)
            job = await jobs.obtener_sin_tenant(job_id)
            if job is None or job.estado == "COMPLETADO":
                return
            job.estado = "EN_CURSO"
            await jobs.liberar_reclamos(job_id)
            await sesion.commit()
            ruc = await RepositorioComprobantes(sesion).empresa_ruc(job.empresa_id)
            ctx = ContextoCarga(
                tenant=ContextoTenant(
                    empresa_id=job.empresa_id, punto_emision_id=job.punto_emision_id, usuario_id=job.creado_por
                ),
                ruc_empresa=ruc,
            )
            pendientes = deque(await jobs.lineas_pendientes(job_id))

        async def carril() -> None:
            while pendientes:
                await self._procesar_linea(job_id, pendientes.popleft(), ctx)

        tareas = [asyncio.create_task(carril()) for _ in range(min(CARRILES_POR_JOB, len(pendientes)))]
        try:
            await asyncio.gather(*tareas)
        except BaseException:
            # N1: si un carril falla, los demás se cancelan y se espera su cancelación antes de cerrar el job.
            for tarea in tareas:
                tarea.cancel()
            await asyncio.gather(*tareas, return_exceptions=True)
            raise

        async with self._fabrica() as sesion:
            jobs = RepositorioJobs(sesion)
            job = await jobs.obtener_sin_tenant(job_id)
            if job is None:
                return
            await jobs.refrescar_contadores(job)
            job.estado = "COMPLETADO"
            job.finalizado_en = ahora_ecuador()
            await sesion.commit()

    async def _cerrar_job_fallido(self, job_id: int) -> None:
        """Cierre de emergencia: las líneas pendientes pasan a ERROR y el job queda COMPLETADO."""
        try:
            async with self._fabrica() as sesion:
                jobs = RepositorioJobs(sesion)
                await jobs.cerrar_pendientes_como_error(job_id, MOTIVO_JOB_FALLIDO)
                job = await jobs.obtener_sin_tenant(job_id)
                if job is not None:
                    await jobs.refrescar_contadores(job)
                    job.estado = "COMPLETADO"
                    job.finalizado_en = ahora_ecuador()
                await sesion.commit()
        except Exception:
            logger.exception("No se pudo cerrar el job %s de comprobantes recibidos", job_id)

    async def _procesar_linea(self, job_id: int, linea_id: int, ctx: ContextoCarga) -> None:
        # Fase 1: claim atómico de la línea y comprobación de duplicado. Se confirma antes de tocar el SRI.
        async with self._fabrica() as sesion:
            jobs = RepositorioJobs(sesion)
            if not await jobs.reclamar_linea(linea_id):
                await sesion.commit()
                return
            linea = await jobs.linea(linea_id)
            clave = linea.clave_acceso
            if await RepositorioComprobantes(sesion).clave_existe(ctx.tenant.empresa_id, clave):
                await self._guardar_linea(sesion, job_id, linea_id, "OMITIDO", YaCreada.default_message, None)
                return
            await sesion.commit()

        # Fase 2: consulta al SRI sin conexión de BD abierta, con el límite del job y el global.
        async with self._semaforo_job(job_id):
            autorizacion = await _consultar_sri(self._cliente, clave)

        # Fase 3: alta del comprobante y resultado de la línea en la misma transacción.
        async with self._fabrica() as sesion:
            try:
                if autorizacion is None:
                    await self._guardar_linea(sesion, job_id, linea_id, "ERROR", MOTIVO_SRI, None)
                    return
                datos = leer_factura(autorizacion.comprobante_xml.strip().encode("utf-8"))
                caso = CasoCarga(sesion, self._cliente)
                id_creado = await caso.crear_desde_datos(
                    ctx,
                    datos,
                    clave=clave,
                    fecha_autorizacion=autorizacion.fecha_autorizacion or datos.fecha_autorizacion_sri,
                    job_id=job_id,
                )
                await self._guardar_linea(sesion, job_id, linea_id, "CREADO", None, id_creado)
            except YaCreada as exc:
                await sesion.rollback()
                await self._guardar_linea(sesion, job_id, linea_id, "OMITIDO", exc.mensaje, None)
            except ComprobanteRecibidoError as exc:
                await sesion.rollback()
                await self._guardar_linea(sesion, job_id, linea_id, "ERROR", exc.mensaje, None)
            except Exception:
                logger.exception("Error al procesar la línea %s del job %s", linea_id, job_id)
                await sesion.rollback()
                await self._guardar_linea(sesion, job_id, linea_id, "ERROR", MOTIVO_INESPERADO, None)

    async def _guardar_linea(self, sesion, job_id: int, linea_id: int, estado: str,
                             motivo: str | None, comprobante_id: int | None) -> None:
        jobs = RepositorioJobs(sesion)
        if await jobs.guardar_resultado(linea_id, estado, motivo, comprobante_id):
            job = await jobs.obtener_sin_tenant(job_id)
            await jobs.refrescar_contadores(job)
        await sesion.commit()


_ejecutor: EjecutorJobs | None = None


def obtener_ejecutor() -> EjecutorJobs:
    global _ejecutor
    if _ejecutor is None:
        _ejecutor = EjecutorJobs(SessionLocal, SriAuthorizationClient(settings.SRI_AUTHORIZATION_URL))
    return _ejecutor


async def reanudar_jobs() -> None:
    """Arranque de la app: reanuda jobs PENDIENTE o EN_CURSO. Solo se procesan sus líneas PENDIENTE."""
    try:
        async with SessionLocal() as sesion:
            pendientes = await RepositorioJobs(sesion).sin_terminar()
    except Exception:
        logger.exception("No se pudieron reanudar los jobs de comprobantes recibidos")
        return
    await obtener_ejecutor().reanudar(pendientes)


async def detener_jobs() -> None:
    if _ejecutor is not None:
        await _ejecutor.cerrar()
