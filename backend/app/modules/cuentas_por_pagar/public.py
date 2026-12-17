"""API pública del módulo cuentas_por_pagar para compras, pagos y notas de crédito de proveedor.

Reglas de uso:
- Todas las funciones son async, reciben una AsyncSession y un tenant (objeto con empresa_id,
  punto_emision_id y usuario_id) y filtran por empresa y punto.
- Solo hacen flush. Nunca hacen commit: la transacción la controla quien llama.
- tipo_documento: "COM" (compra) o "NVC" (nota de venta en compras, fase 7).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal, Protocol

from sqlalchemy import Numeric, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from app.modules.cuentas_por_pagar.application.views import (
    CuotaBloqueada,
    CuotaEditada,
    CuotaPendiente,
    CuotaRef,
    RegistroCambio,
)
from app.modules.cuentas_por_pagar.domain import exceptions as errores
from app.modules.cuentas_por_pagar.domain import reglas
from app.modules.cuentas_por_pagar.infrastructure.persistence import agregados
from app.modules.cuentas_por_pagar.infrastructure.persistence.models import CuentaPorPagarModel
from app.modules.cuentas_por_pagar.infrastructure.persistence.repositories import (
    SqlAlchemyCuentasPorPagarRepositorio,
    _columna_documento,
)
from app.shared.domain.cuotas import construir_cronograma
from app.shared.domain.retencion import repartir_retencion
from app.shared.domain.dinero import CERO, redondear
from app.shared.infrastructure.reloj import ahora

__all__ = [
    "CuotaBloqueada",
    "CuotaPendiente",
    "CuotaRef",
    "CuotaVigente",
    "DatosTercero",
    "TenantLike",
    "abonar",
    "cuotas_vigentes_proveedor",
    "datos_proveedor",
    "direccion_empresa",
    "encabezado_empresa",
    "nombre_usuario",
    "subconsulta_resumen_proveedores",
    "anular_cuotas",
    "bloquear_cuotas",
    "consultar_cuotas",
    "crear_cuotas",
    "cuotas_pendientes_proveedor",
    "recalcular_retencion",
    "devolver_abono",
    "listar_cuotas",
    "subconsulta_saldos",
    "tiene_abonos",
    "totales_por_documento",
]

TipoDocumento = Literal["COM", "NVC"]


class TenantLike(Protocol):
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


def _ref(cuota: CuentaPorPagarModel) -> CuotaRef:
    pagado = (
        CERO
        if cuota.estado == reglas.ESTADO_ANULADA
        else reglas.pagado_cuota(cuota.monto, cuota.retencion, cuota.saldo)
    )
    return CuotaRef(
        id=cuota.id,
        numero_cuota=cuota.numero_cuota,
        fecha_emision=cuota.fecha_emision,
        fecha_vencimiento=cuota.fecha_vencimiento,
        monto=cuota.monto,
        retencion=redondear(cuota.retencion),
        pagado=pagado,
        saldo=cuota.saldo,
        estado=cuota.estado,
    )


def _ids_unicos(ids: Sequence[int]) -> list[int]:
    return list(dict.fromkeys(ids))


async def crear_cuotas(
    session: AsyncSession,
    tenant: TenantLike,
    *,
    proveedor_id: int,
    tipo_documento: TipoDocumento,
    documento_id: int,
    total: Decimal,
    fecha_emision: date,
    fecha_base: date,
    cuotas: int,
    periodicidad: str,
    retencion: Decimal = CERO,
) -> list[CuotaRef]:
    """Crea el cronograma de cuotas del documento. Idempotente: si ya existen, devuelve las existentes.

    `retencion` es el total retenido de la compra: se reparte sobre las cuotas en orden y se resta del saldo.
    """
    tipo = reglas.validar_tipo_documento(tipo_documento)
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    if tipo == reglas.COMPRA and not await repo.bloquear_compra(tenant, documento_id):
        raise errores.DocumentoNoEncontrado()
    if not await repo.existe_proveedor(tenant, proveedor_id):
        raise errores.ProveedorNoEncontrado()

    existentes = await repo.cuotas_documento_orm(tenant, tipo, documento_id)
    if existentes:
        return [_ref(cuota) for cuota in existentes]

    cronograma = construir_cronograma(total, cuotas, fecha_base, periodicidad)
    retenciones = repartir_retencion(retencion, [cuota.monto for cuota in cronograma])
    creado_en = ahora()
    filas = []
    for cuota, retenida in zip(cronograma, retenciones):
        saldo_inicial = reglas.monto_pagable(cuota.monto, retenida)
        filas.append(
            CuentaPorPagarModel(
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                proveedor_id=proveedor_id,
                compra_id=documento_id if tipo == reglas.COMPRA else None,
                nota_venta_compra_id=documento_id if tipo == reglas.NOTA_VENTA_COMPRA else None,
                numero_cuota=cuota.numero,
                fecha_emision=fecha_emision,
                fecha_vencimiento=cuota.fecha_vencimiento,
                monto=cuota.monto,
                retencion=retenida,
                saldo=saldo_inicial,
                estado=reglas.estado_de_cuota(cuota.monto, retenida, saldo_inicial),
                moneda="USD",
                creado_por=tenant.usuario_id,
                creado_en=creado_en,
            )
        )
    await repo.insertar(filas)
    return [_ref(cuota) for cuota in filas]


async def listar_cuotas(
    session: AsyncSession, tenant: TenantLike, tipo_documento: TipoDocumento, documento_id: int
) -> list[CuotaRef]:
    tipo = reglas.validar_tipo_documento(tipo_documento)
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    return [_ref(c) for c in await repo.cuotas_documento_orm(tenant, tipo, documento_id)]


async def totales_por_documento(
    session: AsyncSession, tenant: TenantLike, tipo_documento: TipoDocumento, ids: Sequence[int]
) -> dict[int, tuple[Decimal, Decimal]]:
    """{documento_id: (pagado, saldo)} para cada id pedido. Sin cuotas o anulado: (0, 0)."""
    tipo = reglas.validar_tipo_documento(tipo_documento)
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    encontrados = await repo.saldos_por_documento(tenant, tipo, ids_unicos)
    return {doc_id: encontrados.get(doc_id, (CERO, CERO)) for doc_id in ids_unicos}


def subconsulta_saldos(tipo_documento: TipoDocumento) -> Subquery:
    """Subconsulta (documento_id, pagado, saldo) por documento, para ordenar, filtrar o totalizar en compras.

    No filtra por tenant: el llamador debe unirla a sus propias filas ya filtradas por empresa y punto.
    Las cuotas anuladas no suman pagado ni saldo.
    """
    tipo = reglas.validar_tipo_documento(tipo_documento)
    cp = CuentaPorPagarModel.__table__
    columna = _columna_documento(cp, tipo)
    cero = cast(0, Numeric(14, 2))
    return (
        select(
            columna.label("documento_id"),
            func.sum(
                case((cp.c.estado != reglas.ESTADO_ANULADA, cp.c.monto - cp.c.retencion - cp.c.saldo), else_=cero)
            ).label("pagado"),
            func.sum(case((cp.c.estado != reglas.ESTADO_ANULADA, cp.c.saldo), else_=cero)).label("saldo"),
        )
        .where(cp.c.eliminado_en.is_(None), columna.is_not(None))
        .group_by(columna)
        .subquery(f"saldos_cuentas_{tipo.lower()}")
    )


async def tiene_abonos(
    session: AsyncSession, tenant: TenantLike, tipo_documento: TipoDocumento, documento_id: int
) -> bool:
    tipo = reglas.validar_tipo_documento(tipo_documento)
    return await SqlAlchemyCuentasPorPagarRepositorio(session).hay_abonos(tenant, tipo, documento_id)


async def anular_cuotas(
    session: AsyncSession, tenant: TenantLike, tipo_documento: TipoDocumento, documento_id: int
) -> int:
    """Anula las cuotas del documento (estado ANULADA, saldo 0). 409 si ya hay abonos. Devuelve cuántas anuló."""
    tipo = reglas.validar_tipo_documento(tipo_documento)
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    cuotas = await repo.cuotas_documento_orm(tenant, tipo, documento_id, bloquear=True)
    if any(c.estado != reglas.ESTADO_ANULADA and c.saldo < reglas.monto_pagable(c.monto, c.retencion) for c in cuotas):
        raise errores.TieneAbonos()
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


async def recalcular_retencion(
    session: AsyncSession, tenant: TenantLike, tipo_documento: TipoDocumento, documento_id: int, retencion: Decimal
) -> None:
    """Reparte de nuevo la retención total sobre las cuotas del documento (sin abonos) y ajusta saldo y estado.

    Queda historial en cuentas_por_pagar_cambios (campo "retencion"). 409 si hay pagos aplicados.
    No hace commit: lo controla quien llama.
    """
    tipo = reglas.validar_tipo_documento(tipo_documento)
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    cuotas = await repo.cuotas_documento_orm(tenant, tipo, documento_id, bloquear=True)
    if not cuotas:
        return
    if any(c.estado != reglas.ESTADO_ANULADA and c.saldo < reglas.monto_pagable(c.monto, c.retencion) for c in cuotas):
        raise errores.TieneAbonos("NO SE PUEDEN CAMBIAR LAS RETENCIONES: LA COMPRA TIENE PAGOS APLICADOS")
    repartos = repartir_retencion(retencion, [c.monto for c in cuotas])
    actualizado = ahora()
    editadas: list[CuotaEditada] = []
    registros: list[RegistroCambio] = []
    for cuota, nueva in zip(cuotas, repartos):
        if cuota.estado == reglas.ESTADO_ANULADA or nueva == redondear(cuota.retencion):
            continue
        saldo = reglas.monto_pagable(cuota.monto, nueva)  # sin abonos: el saldo es todo lo pagable
        editadas.append(
            CuotaEditada(
                id=cuota.id,
                fecha_vencimiento=cuota.fecha_vencimiento,
                monto=cuota.monto,
                retencion=nueva,
                saldo=saldo,
                estado=reglas.estado_de_cuota(cuota.monto, nueva, saldo),
            )
        )
        registros.append(
            RegistroCambio(
                cuota_id=cuota.id,
                numero_cuota=cuota.numero_cuota,
                campo="retencion",
                valor_anterior=str(redondear(cuota.retencion)),
                valor_nuevo=str(nueva),
            )
        )
    if editadas:
        await repo.aplicar_cronograma(tenant, tipo, documento_id, editadas, registros, tenant.usuario_id, actualizado)
    await session.flush()


async def _cuotas_bloqueadas(repo, tenant: TenantLike, cuotas) -> list[CuotaBloqueada]:
    compra_ids = [c.compra_id for c in cuotas if c.compra_id is not None]
    numeros = await repo.numeros_compra(tenant, compra_ids)
    nota_ids = [c.nota_venta_compra_id for c in cuotas if c.nota_venta_compra_id is not None]
    numeros_nota = await repo.numeros_nota(tenant, nota_ids)
    resultado: list[CuotaBloqueada] = []
    for c in cuotas:
        es_compra = c.compra_id is not None
        resultado.append(
            CuotaBloqueada(
                id=c.id,
                proveedor_id=c.proveedor_id,
                tipo_documento=reglas.COMPRA if es_compra else reglas.NOTA_VENTA_COMPRA,
                documento_id=c.compra_id if es_compra else c.nota_venta_compra_id,
                numero_documento=numeros.get(c.compra_id) if es_compra else numeros_nota.get(c.nota_venta_compra_id),
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                saldo=c.saldo,
                estado=c.estado,
            )
        )
    return resultado


async def bloquear_cuotas(session: AsyncSession, tenant: TenantLike, ids: Sequence[int]) -> list[CuotaBloqueada]:
    """Bloquea las cuotas (FOR UPDATE) ordenadas por id. 404 si alguna no es del tenant."""
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    cuotas = await repo.cuotas_por_ids_orm(tenant, ids_unicos, bloquear=True)
    if len(cuotas) != len(ids_unicos):
        raise errores.CuotaNoEncontrada()
    return await _cuotas_bloqueadas(repo, tenant, cuotas)


async def consultar_cuotas(session: AsyncSession, tenant: TenantLike, ids: Sequence[int]) -> list[CuotaBloqueada]:
    """Lectura sin bloqueo de cuotas del tenant. Ids inexistentes o ajenos simplemente no aparecen."""
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    ids_unicos = _ids_unicos(ids)
    if not ids_unicos:
        return []
    cuotas = await repo.cuotas_por_ids_orm(tenant, ids_unicos, bloquear=False)
    return await _cuotas_bloqueadas(repo, tenant, cuotas)


async def abonar(
    session: AsyncSession, tenant: TenantLike, asignaciones: Sequence[tuple[int, Decimal]]
) -> None:
    """Resta cada monto del saldo de su cuota (cuotas bloqueadas). Rechaza montos <= 0 o mayores al saldo."""
    ids = [cuota_id for cuota_id, _ in asignaciones]
    if len(set(ids)) != len(ids):
        raise errores.AbonoInvalido("CUOTA REPETIDA EN EL MISMO ABONO")
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    cuotas = {c.id: c for c in await repo.cuotas_por_ids_orm(tenant, ids, bloquear=True)}
    if len(cuotas) != len(ids):
        raise errores.CuotaNoEncontrada()
    cambios = [
        (cuotas[cuota_id], *reglas.aplicar_abono(cuotas[cuota_id].monto, cuotas[cuota_id].saldo,
                                                 cuotas[cuota_id].estado, monto,
                                                 retencion=cuotas[cuota_id].retencion))
        for cuota_id, monto in asignaciones
    ]
    actualizado = ahora()
    for cuota, nuevo_saldo, nuevo_estado in cambios:
        cuota.saldo = nuevo_saldo
        cuota.estado = nuevo_estado
        cuota.actualizado_por = tenant.usuario_id
        cuota.actualizado_en = actualizado
    await session.flush()


async def devolver_abono(
    session: AsyncSession, tenant: TenantLike, asignaciones: Sequence[tuple[int, Decimal]]
) -> None:
    """Suma cada monto al saldo de su cuota. Rechaza devolver más de lo abonado."""
    ids = [cuota_id for cuota_id, _ in asignaciones]
    if len(set(ids)) != len(ids):
        raise errores.DevolucionInvalida("CUOTA REPETIDA EN LA MISMA DEVOLUCIÓN")
    repo = SqlAlchemyCuentasPorPagarRepositorio(session)
    cuotas = {c.id: c for c in await repo.cuotas_por_ids_orm(tenant, ids, bloquear=True)}
    if len(cuotas) != len(ids):
        raise errores.CuotaNoEncontrada()
    cambios = [
        (cuotas[cuota_id], *reglas.devolver_abono(cuotas[cuota_id].monto, cuotas[cuota_id].saldo,
                                                  cuotas[cuota_id].estado, monto,
                                                  retencion=cuotas[cuota_id].retencion))
        for cuota_id, monto in asignaciones
    ]
    actualizado = ahora()
    for cuota, nuevo_saldo, nuevo_estado in cambios:
        cuota.saldo = nuevo_saldo
        cuota.estado = nuevo_estado
        cuota.actualizado_por = tenant.usuario_id
        cuota.actualizado_en = actualizado
    await session.flush()


async def cuotas_pendientes_proveedor(
    session: AsyncSession, tenant: TenantLike, proveedor_id: int
) -> list[CuotaPendiente]:
    """Cuotas con saldo de un proveedor (sin anuladas), por vencimiento."""
    filas = await SqlAlchemyCuentasPorPagarRepositorio(session).pendientes_proveedor(tenant, proveedor_id)
    return [
        CuotaPendiente(
            id=f["id"],
            proveedor_id=f["proveedor_id"],
            tipo_documento=reglas.COMPRA if f["compra_id"] is not None else reglas.NOTA_VENTA_COMPRA,
            documento_id=f["compra_id"] if f["compra_id"] is not None else f["nota_venta_compra_id"],
            numero_documento=f["numero_documento"],
            numero_cuota=f["numero_cuota"],
            fecha_vencimiento=f["fecha_vencimiento"],
            monto=f["monto"],
            retencion=redondear(f["retencion"]),
            pagado=reglas.pagado_cuota(f["monto"], f["retencion"], f["saldo"]),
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
    """Cuota no anulada con su documento. `retencion` es la parte retenida (se resta del saldo)."""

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


def subconsulta_resumen_proveedores(tenant: TenantLike, hoy: date):
    """Subconsulta por proveedor (tercero_id, nombre, documentos, cuotas, total, pagado, retencion, saldo,
    por_vencer, vencido_1_30, vencido_31_60, vencido_61_90, vencido_mas_90) a la fecha `hoy`.
    No hace SELECT por sí sola: el llamador la consulta con sus propios filtros."""
    return agregados.subconsulta_resumen_proveedores(tenant.empresa_id, tenant.punto_emision_id, hoy)


async def datos_proveedor(session: AsyncSession, tenant: TenantLike, proveedor_id: int) -> DatosTercero | None:
    fila = await agregados.datos_proveedor(session, tenant.empresa_id, proveedor_id)
    return None if fila is None else DatosTercero(**fila)


async def cuotas_vigentes_proveedor(session: AsyncSession, tenant: TenantLike, proveedor_id: int) -> list[CuotaVigente]:
    """Cuotas no anuladas del proveedor con su documento (compra o nota de venta en compra)."""
    filas = await agregados.cuotas_vigentes_proveedor(
        session, tenant.empresa_id, tenant.punto_emision_id, proveedor_id
    )
    return [CuotaVigente(**f) for f in filas]


async def encabezado_empresa(session: AsyncSession, tenant: TenantLike) -> tuple[str, str | None, str | None]:
    """(nombre, ruc, ruta_logo) de la empresa del tenant."""
    return await agregados.encabezado_empresa(session, tenant.empresa_id)


async def direccion_empresa(session: AsyncSession, tenant: TenantLike) -> str | None:
    """Dirección matriz de la empresa del tenant (para encabezados de PDF)."""
    return await agregados.direccion_empresa(session, tenant.empresa_id)


async def nombre_usuario(session: AsyncSession, usuario_id: int) -> str | None:
    return await agregados.nombre_usuario(session, usuario_id)
