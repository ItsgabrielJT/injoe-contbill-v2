"""Repositorio de jobs de carga TXT y sus líneas. No hace commit: lo confirma el caso de uso o el worker."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ComprobanteRecibidoImportJobLineaModel,
    ComprobanteRecibidoImportJobModel,
)

ESTADOS_ACTIVOS = ("PENDIENTE", "EN_CURSO")


class RepositorioJobs:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def agregar(self, objeto) -> None:
        self.session.add(objeto)

    async def flush(self) -> None:
        await self.session.flush()

    async def obtener(self, empresa_id: int, punto_emision_id: int, job_id: int) -> ComprobanteRecibidoImportJobModel | None:
        return await self.session.scalar(
            select(ComprobanteRecibidoImportJobModel).where(
                ComprobanteRecibidoImportJobModel.id == job_id,
                ComprobanteRecibidoImportJobModel.empresa_id == empresa_id,
                ComprobanteRecibidoImportJobModel.punto_emision_id == punto_emision_id,
            )
        )

    async def obtener_sin_tenant(self, job_id: int) -> ComprobanteRecibidoImportJobModel | None:
        """Solo para el worker en segundo plano, que ya conoce el job por id."""
        return await self.session.get(ComprobanteRecibidoImportJobModel, job_id)

    async def linea(self, linea_id: int) -> ComprobanteRecibidoImportJobLineaModel | None:
        return await self.session.get(ComprobanteRecibidoImportJobLineaModel, linea_id)

    async def lineas_pendientes(self, job_id: int) -> list[int]:
        filas = await self.session.scalars(
            select(ComprobanteRecibidoImportJobLineaModel.id)
            .where(
                ComprobanteRecibidoImportJobLineaModel.job_id == job_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "PENDIENTE",
            )
            .order_by(ComprobanteRecibidoImportJobLineaModel.id)
        )
        return list(filas.all())

    async def lineas_error(self, job_id: int) -> list[ComprobanteRecibidoImportJobLineaModel]:
        filas = await self.session.scalars(
            select(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.job_id == job_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "ERROR",
            )
            .order_by(ComprobanteRecibidoImportJobLineaModel.id)
        )
        return list(filas.all())

    async def activos_de_empresa(self, empresa_id: int, punto_emision_id: int) -> list[ComprobanteRecibidoImportJobModel]:
        filas = await self.session.scalars(
            select(ComprobanteRecibidoImportJobModel)
            .where(
                ComprobanteRecibidoImportJobModel.empresa_id == empresa_id,
                ComprobanteRecibidoImportJobModel.punto_emision_id == punto_emision_id,
                ComprobanteRecibidoImportJobModel.estado.in_(ESTADOS_ACTIVOS),
            )
            .order_by(ComprobanteRecibidoImportJobModel.id)
        )
        return list(filas.all())

    async def sin_terminar(self) -> list[tuple[int, int]]:
        """(job_id, empresa_id) de los jobs PENDIENTE o EN_CURSO de todas las empresas (reanudación al arrancar)."""
        filas = await self.session.execute(
            select(ComprobanteRecibidoImportJobModel.id, ComprobanteRecibidoImportJobModel.empresa_id)
            .where(ComprobanteRecibidoImportJobModel.estado.in_(ESTADOS_ACTIVOS))
            .order_by(ComprobanteRecibidoImportJobModel.id)
        )
        return [(f[0], f[1]) for f in filas.all()]

    async def siguiente_pendiente(self, empresa_id: int) -> int | None:
        return await self.session.scalar(
            select(ComprobanteRecibidoImportJobModel.id)
            .where(
                ComprobanteRecibidoImportJobModel.empresa_id == empresa_id,
                ComprobanteRecibidoImportJobModel.estado == "PENDIENTE",
            )
            .order_by(ComprobanteRecibidoImportJobModel.id)
            .limit(1)
        )

    async def refrescar_contadores(self, job: ComprobanteRecibidoImportJobModel) -> None:
        """Recalcula cargados, omitidos y errores a partir de las líneas."""
        filas = await self.session.execute(
            select(ComprobanteRecibidoImportJobLineaModel.estado, func.count(ComprobanteRecibidoImportJobLineaModel.id))
            .where(ComprobanteRecibidoImportJobLineaModel.job_id == job.id)
            .group_by(ComprobanteRecibidoImportJobLineaModel.estado)
        )
        conteo = {estado: int(total) for estado, total in filas.all()}
        job.cargados = conteo.get("CREADO", 0)
        job.omitidos = conteo.get("OMITIDO", 0)
        job.errores = conteo.get("ERROR", 0)

    async def reintentar_errores(self, job_id: int) -> None:
        await self.session.execute(
            update(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.job_id == job_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "ERROR",
            )
            .values(estado="PENDIENTE", motivo=None)
        )

    async def reclamar_linea(self, linea_id: int) -> bool:
        """Claim atómico: solo gana un worker. Hay que confirmar la transacción para que sea visible."""
        resultado = await self.session.execute(
            update(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.id == linea_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "PENDIENTE",
                ComprobanteRecibidoImportJobLineaModel.en_proceso_desde.is_(None),
            )
            .values(en_proceso_desde=datetime.now().astimezone())
        )
        return resultado.rowcount == 1

    async def liberar_reclamos(self, job_id: int) -> None:
        """Al arrancar el job: quita reclamos huérfanos (un proceso anterior pudo caerse)."""
        await self.session.execute(
            update(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.job_id == job_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "PENDIENTE",
            )
            .values(en_proceso_desde=None)
        )

    async def guardar_resultado(self, linea_id: int, estado: str, motivo: str | None, comprobante_id: int | None) -> bool:
        """Escribe el resultado solo si la línea sigue PENDIENTE (no pisa CREADO/OMITIDO/ERROR de otro proceso)."""
        resultado = await self.session.execute(
            update(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.id == linea_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "PENDIENTE",
            )
            .values(estado=estado, motivo=motivo, comprobante_id=comprobante_id, en_proceso_desde=None)
        )
        return resultado.rowcount == 1

    async def cerrar_pendientes_como_error(self, job_id: int, motivo: str) -> None:
        """Cierre de emergencia del job: las líneas que quedaron PENDIENTE pasan a ERROR con motivo."""
        await self.session.execute(
            update(ComprobanteRecibidoImportJobLineaModel)
            .where(
                ComprobanteRecibidoImportJobLineaModel.job_id == job_id,
                ComprobanteRecibidoImportJobLineaModel.estado == "PENDIENTE",
            )
            .values(estado="ERROR", motivo=motivo, en_proceso_desde=None)
        )

