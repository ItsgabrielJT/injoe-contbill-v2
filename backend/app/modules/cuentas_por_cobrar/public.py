"""API pública del módulo cuentas_por_cobrar para facturación (CxC automática, anulación y anteriores) y cobros.

Reglas de uso:
- Todas las funciones son async, reciben una AsyncSession y un tenant (objeto con empresa_id,
  punto_emision_id y usuario_id) y filtran por empresa y punto.
- Solo hacen flush. Nunca hacen commit: la transacción la controla quien llama.
- tipo_documento: solo "FAC" (factura). La CxC nace de la factura autorizada.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_cobrar.infrastructure.persistence import agregados

from app.modules.cuentas_por_cobrar.application.views import (
    CobroAplicado,
    CuotaBloqueada,
    CuotaPendiente,
    CuotaRef,
)
from app.modules.cuentas_por_cobrar.application.use_cases.cuotas import crear_cuotas_factura
from app.modules.cuentas_por_cobrar.domain import exceptions as errores
from app.modules.cuentas_por_cobrar.domain import reglas
from app.modules.cuentas_por_cobrar.infrastructure.cobros_aplicados import CobrosDeCuotas
from app.modules.cuentas_por_cobrar.infrastructure.persistence.repositories import (
    SqlAlchemyCuentasPorCobrarRepositorio,
)
from app.shared.domain.dinero import CERO, redondear
from app.shared.infrastructure.reloj import ahora

__all__ = [
    "CobroAplicado",
    "CuotaBloqueada",
    "CuotaPendiente",
    "CuotaRef",
    "TenantLike",
    "abonar",
    "anular_cuotas",
    "bloquear_cuotas",
    "cobros_aplicados",
    "consultar_cuotas",
    "crear_cuotas",
    "cuotas_pendientes_cliente",
    "cuotas_vigentes_cliente",
    "datos_cliente",
    "devolver_abono",
    "listar_cuotas",
    "subconsulta_resumen_clientes",
    "tiene_cobros",
    "totales_por_documento",
    "CuotaVigente",
    "DatosTercero",
]


class TenantLike(Protocol):
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


def _cobros(session: AsyncSession) -> CobrosDeCuotas:
    return CobrosDeCuotas(session)


def _ref(cuota) -> CuotaRef:
    pagado = CERO if cuota.estado == reglas.ESTADO_ANULADA else reglas.pagado_cuota(cuota.monto, cuota.saldo)
    return CuotaRef(
        id=cuota.id,
        numero_cuota=cuota.numero_cuota,
        fecha_emision=cuota.fecha_emision,
        fecha_vencimiento=cuota.fecha_vencimiento,
        monto=cuota.monto,
        pagado=redondear(pagado),
        saldo=cuota.saldo,
        estado=cuota.estado,
    )


def _ids_unicos(ids: Sequence[int]) -> list[int]:
    return list(dict.fromkeys(ids))


async def crear_cuotas(
    session: AsyncSession,
    tenant: TenantLike,
    *,
    factura_id: int,
    total: Decimal,
    fecha_emision: date,
    fecha_base: date,
    cuotas: int,
    periodicidad: str,
) -> list[CuotaRef]:
    """Crea el cronograma de cuotas de la factura. Idempotente: si ya existen, devuelve las existentes.

    Sin tipo de crédito la factura es de contado: cuotas=1 y la cuota vence en la fecha base.
    """
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    filas = await crear_cuotas_factura(
        repo,
        tenant,
        factura_id=factura_id,
        total=total,
        fecha_emision=fecha_emision,
        fecha_base=fecha_base,
        cuotas=cuotas,
        periodicidad=periodicidad,
        ahora=ahora(),
    )
    return [_ref(cuota) for cuota in filas]


async def listar_cuotas(session: AsyncSession, tenant: TenantLike, factura_id: int) -> list[CuotaRef]:
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    return [_ref(c) for c in await repo.cuotas_documento_orm(tenant, factura_id)]


async def totales_por_documento(
    session: AsyncSession, tenant: TenantLike, ids: Sequence[int]
) -> dict[int, tuple[Decimal, Decimal]]:
    """{factura_id: (pagado, saldo)} para cada id pedido. Sin cuotas o anulado: (0, 0)."""
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    encontrados = await repo.saldos_por_documento(tenant, ids_unicos)
    return {doc_id: encontrados.get(doc_id, (CERO, CERO)) for doc_id in ids_unicos}


async def tiene_cobros(session: AsyncSession, tenant: TenantLike, factura_id: int) -> bool:
    """True si alguna cuota de la factura tiene cobros vigentes (módulo cobros)."""
    cuotas = await SqlAlchemyCuentasPorCobrarRepositorio(session).cuotas_documento_orm(tenant, factura_id)
    return await _cobros(session).tiene_cobros_vigentes(tenant, [c.id for c in cuotas]) if cuotas else False


async def cobros_aplicados(session: AsyncSession, tenant: TenantLike, factura_id: int) -> list[CobroAplicado]:
    cuotas = await SqlAlchemyCuentasPorCobrarRepositorio(session).cuotas_documento_orm(tenant, factura_id)
    return await _cobros(session).de_cuotas(tenant, [c.id for c in cuotas]) if cuotas else []


async def anular_cuotas(session: AsyncSession, tenant: TenantLike, factura_id: int) -> int:
    """Anula las cuotas de la factura (estado ANULADA, saldo 0). 409 si tiene cobros vigentes.
    Devuelve cuántas anuló. Solo hace flush."""
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    cuotas = await repo.cuotas_documento_orm(tenant, factura_id, bloquear=True)
    if cuotas and await _cobros(session).tiene_cobros_vigentes(tenant, [c.id for c in cuotas]):
        raise errores.TieneCobros()
    actualizado = ahora()
    anuladas = 0
    for cuota in cuotas:
        if cuota.estado == reglas.ESTADO_ANULADA:
            continue
        cuota.estado = reglas.ESTADO_ANULADA
        cuota.saldo = CERO
        cuota.actualizado_por = tenant.usuario_id
        cuota.actualizado_en = actualizado
        anuladas += 1
    await session.flush()
    return anuladas


async def bloquear_cuotas(session: AsyncSession, tenant: TenantLike, ids: Sequence[int]) -> list[CuotaBloqueada]:
    """Bloquea las cuotas (FOR UPDATE) ordenadas por id. 404 si alguna no es del tenant."""
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    cuotas = await repo.cuotas_por_ids_orm(tenant, ids_unicos, bloquear=True)
    if len(cuotas) != len(ids_unicos):
        raise errores.CuotaNoEncontrada()
    return await _cuotas_bloqueadas(repo, tenant, cuotas)


async def consultar_cuotas(session: AsyncSession, tenant: TenantLike, ids: Sequence[int]) -> list[CuotaBloqueada]:
    """Lectura sin bloqueo de cuotas del tenant. Ids inexistentes o ajenos simplemente no aparecen."""
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    if not ids_unicos:
        return []
    cuotas = await repo.cuotas_por_ids_orm(tenant, ids_unicos, bloquear=False)
    return await _cuotas_bloqueadas(repo, tenant, cuotas)


async def _cuotas_bloqueadas(repo: SqlAlchemyCuentasPorCobrarRepositorio, tenant: TenantLike, cuotas) -> list[CuotaBloqueada]:
    numeros = await repo.numeros_factura(tenant, [c.factura_id for c in cuotas])
    return [
        CuotaBloqueada(
            id=c.id,
            cliente_id=c.cliente_id,
            tipo_documento=reglas.FACTURA,
            documento_id=c.factura_id,
            numero_documento=numeros.get(c.factura_id),
            numero_cuota=c.numero_cuota,
            fecha_vencimiento=c.fecha_vencimiento,
            monto=c.monto,
            saldo=c.saldo,
            estado=c.estado,
        )
        for c in cuotas
    ]


async def abonar(session: AsyncSession, tenant: TenantLike, asignaciones: Sequence[tuple[int, Decimal]]) -> None:
    """Resta cada monto del saldo de su cuota (cuotas bloqueadas). Rechaza montos <= 0 o mayores al saldo."""
    ids = [cuota_id for cuota_id, _ in asignaciones]
    if len(set(ids)) != len(ids):
        raise errores.AbonoInvalido("CUOTA REPETIDA EN EL MISMO COBRO")
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    cuotas = {c.id: c for c in await repo.cuotas_por_ids_orm(tenant, ids, bloquear=True)}
    if len(cuotas) != len(ids):
        raise errores.CuotaNoEncontrada()
    cambios = [
        (cuotas[cuota_id], *reglas.aplicar_abono(cuotas[cuota_id].monto, cuotas[cuota_id].saldo,
                                                 cuotas[cuota_id].estado, monto))
        for cuota_id, monto in asignaciones
    ]
    actualizado = ahora()
    for cuota, nuevo_saldo, nuevo_estado in cambios:
        cuota.saldo = nuevo_saldo
        cuota.estado = nuevo_estado
        cuota.actualizado_por = tenant.usuario_id
        cuota.actualizado_en = actualizado
    await session.flush()


async def devolver_abono(session: AsyncSession, tenant: TenantLike, asignaciones: Sequence[tuple[int, Decimal]]) -> None:
    """Suma cada monto al saldo de su cuota. Rechaza devolver más de lo cobrado."""
    ids = [cuota_id for cuota_id, _ in asignaciones]
    if len(set(ids)) != len(ids):
        raise errores.DevolucionInvalida("CUOTA REPETIDA EN LA MISMA DEVOLUCIÓN")
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    cuotas = {c.id: c for c in await repo.cuotas_por_ids_orm(tenant, ids, bloquear=True)}
    if len(cuotas) != len(ids):
        raise errores.CuotaNoEncontrada()
    cambios = [
        (cuotas[cuota_id], *reglas.devolver_abono(cuotas[cuota_id].monto, cuotas[cuota_id].saldo,
                                                  cuotas[cuota_id].estado, monto))
        for cuota_id, monto in asignaciones
    ]
    actualizado = ahora()
    for cuota, nuevo_saldo, nuevo_estado in cambios:
        cuota.saldo = nuevo_saldo
        cuota.estado = nuevo_estado
        cuota.actualizado_por = tenant.usuario_id
        cuota.actualizado_en = actualizado
    await session.flush()


async def cuotas_pendientes_cliente(
    session: AsyncSession, tenant: TenantLike, cliente_id: int
) -> list[CuotaPendiente]:
    """Cuotas con saldo de un cliente (sin anuladas), por vencimiento."""
    filas = await SqlAlchemyCuentasPorCobrarRepositorio(session).pendientes_cliente(tenant, cliente_id)
    return [
        CuotaPendiente(
            id=f["id"],
            cliente_id=f["cliente_id"],
            tipo_documento=reglas.FACTURA,
            documento_id=f["factura_id"],
            numero_documento=f["numero_documento"],
            numero_cuota=f["numero_cuota"],
            fecha_vencimiento=f["fecha_vencimiento"],
            monto=f["monto"],
            pagado=reglas.pagado_cuota(f["monto"], f["saldo"]),
            saldo=f["saldo"],
            estado=f["estado"],
        )
        for f in filas
    ]


# ---------- lecturas agregadas (resumen de cartera y estado de cuenta; solo SELECT) ----------


@dataclass(frozen=True)
class DatosTercero:
    id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None


@dataclass(frozen=True)
class CuotaVigente:
    """Cuota no anulada con su factura. `retencion` es siempre cero en cuentas por cobrar."""

    id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal
    saldo: Decimal


def subconsulta_resumen_clientes(tenant: TenantLike, hoy: date):
    """Subconsulta por cliente (tercero_id, nombre, documentos, cuotas, total, pagado, retencion, saldo,
    por_vencer, vencido_1_30, vencido_31_60, vencido_61_90, vencido_mas_90) a la fecha `hoy`.
    No hace SELECT por sí sola: el llamador la consulta con sus propios filtros."""
    return agregados.subconsulta_resumen_clientes(tenant.empresa_id, tenant.punto_emision_id, hoy)


async def datos_cliente(session: AsyncSession, tenant: TenantLike, cliente_id: int) -> DatosTercero | None:
    fila = await agregados.datos_cliente(session, tenant.empresa_id, cliente_id)
    return None if fila is None else DatosTercero(**fila)


async def cuotas_vigentes_cliente(session: AsyncSession, tenant: TenantLike, cliente_id: int) -> list[CuotaVigente]:
    """Cuotas no anuladas del cliente con su factura."""
    filas = await agregados.cuotas_vigentes_cliente(session, tenant.empresa_id, tenant.punto_emision_id, cliente_id)
    return [CuotaVigente(**f) for f in filas]
