"""Lecturas agregadas de cuentas por pagar para resumen de cartera y estado de cuenta (solo SELECT).

Todo filtra por empresa y punto. Las cuotas ANULADAS no cuentan en ningún agregado.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import Date, Integer, Numeric, and_, case, cast, func, literal, null, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from app.modules.cuentas_por_pagar.domain import reglas
from app.modules.cuentas_por_pagar.infrastructure.persistence.models import (
    CuentaPorPagarModel,
    compras_ref,
    empresas_ref,
    notas_venta_compra_ref,
    proveedores_ref,
    usuarios_ref,
)

CERO_NUMERICO = cast(0, Numeric(14, 2))


def subconsulta_resumen_proveedores(empresa_id: int, punto_emision_id: int, hoy: date) -> Subquery:
    """Una fila por proveedor con cuotas vigentes, con conteos, totales y tramos de antigüedad a `hoy`.

    Columnas: tercero_id, nombre, identificacion, telefono, correo, documentos, cuotas, total, pagado,
    retencion, saldo, por_vencer, vencido_1_30, vencido_31_60, vencido_61_90, vencido_mas_90.
    Antigüedad: días desde el vencimiento solo si la cuota tiene saldo y ya venció (vence hoy = por vencer).
    """
    cp = CuentaPorPagarModel.__table__
    fecha_corte = literal(hoy, Date)
    dias = case(
        (
            and_(cp.c.saldo > 0, cp.c.fecha_vencimiento < fecha_corte),
            cast(fecha_corte - cp.c.fecha_vencimiento, Integer),
        ),
        else_=null(),
    )

    def tramo(condicion) -> Any:
        return func.sum(case((condicion, cp.c.saldo), else_=CERO_NUMERICO))

    nombre = func.coalesce(func.nullif(proveedores_ref.c.razon_social, ""), proveedores_ref.c.nombres)
    return (
        select(
            cp.c.proveedor_id.label("tercero_id"),
            nombre.label("nombre"),
            proveedores_ref.c.identificacion.label("identificacion"),
            proveedores_ref.c.telefono.label("telefono"),
            proveedores_ref.c.correo.label("correo"),
            func.count(func.distinct(func.coalesce(cp.c.compra_id, cp.c.nota_venta_compra_id))).label("documentos"),
            func.count(cp.c.id).label("cuotas"),
            func.sum(cp.c.monto).label("total"),
            func.sum(cp.c.monto - cp.c.retencion - cp.c.saldo).label("pagado"),
            func.sum(cp.c.retencion).label("retencion"),
            func.sum(cp.c.saldo).label("saldo"),
            tramo(dias.is_(None)).label("por_vencer"),
            tramo(and_(dias >= 1, dias <= 30)).label("vencido_1_30"),
            tramo(and_(dias >= 31, dias <= 60)).label("vencido_31_60"),
            tramo(and_(dias >= 61, dias <= 90)).label("vencido_61_90"),
            tramo(dias >= 91).label("vencido_mas_90"),
        )
        .select_from(
            cp.outerjoin(
                proveedores_ref,
                and_(proveedores_ref.c.id == cp.c.proveedor_id, proveedores_ref.c.empresa_id == empresa_id),
            )
        )
        .where(
            cp.c.empresa_id == empresa_id,
            cp.c.punto_emision_id == punto_emision_id,
            cp.c.eliminado_en.is_(None),
            cp.c.estado != reglas.ESTADO_ANULADA,
        )
        .group_by(
            cp.c.proveedor_id,
            proveedores_ref.c.razon_social,
            proveedores_ref.c.nombres,
            proveedores_ref.c.identificacion,
            proveedores_ref.c.telefono,
            proveedores_ref.c.correo,
        )
        .subquery("resumen_proveedores")
    )


async def datos_proveedor(session: AsyncSession, empresa_id: int, proveedor_id: int) -> dict | None:
    fila = (
        await session.execute(
            select(
                proveedores_ref.c.id,
                func.coalesce(func.nullif(proveedores_ref.c.razon_social, ""), proveedores_ref.c.nombres),
                proveedores_ref.c.identificacion,
                proveedores_ref.c.telefono,
                proveedores_ref.c.correo,
            ).where(proveedores_ref.c.id == proveedor_id, proveedores_ref.c.empresa_id == empresa_id)
        )
    ).one_or_none()
    if fila is None:
        return None
    return {"id": fila[0], "nombre": fila[1] or "", "identificacion": fila[2] or "", "telefono": fila[3], "correo": fila[4]}


async def cuotas_vigentes_proveedor(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, proveedor_id: int
) -> list[dict]:
    """Cuotas no anuladas de un proveedor con su documento (compra o nota de venta en compra)."""
    cp = CuentaPorPagarModel.__table__
    consulta = (
        select(
            cp.c.id,
            cp.c.compra_id,
            cp.c.nota_venta_compra_id,
            func.coalesce(compras_ref.c.numero_documento, notas_venta_compra_ref.c.numero_nota).label("numero_documento"),
            cp.c.numero_cuota,
            cp.c.fecha_emision,
            cp.c.fecha_vencimiento,
            cp.c.monto,
            cp.c.retencion,
            cp.c.saldo,
            cp.c.estado,
        )
        .select_from(
            cp.outerjoin(compras_ref, compras_ref.c.id == cp.c.compra_id).outerjoin(
                notas_venta_compra_ref, notas_venta_compra_ref.c.id == cp.c.nota_venta_compra_id
            )
        )
        .where(
            cp.c.empresa_id == empresa_id,
            cp.c.punto_emision_id == punto_emision_id,
            cp.c.eliminado_en.is_(None),
            cp.c.proveedor_id == proveedor_id,
            cp.c.estado != reglas.ESTADO_ANULADA,
        )
        .order_by(cp.c.fecha_emision, cp.c.compra_id, cp.c.nota_venta_compra_id, cp.c.numero_cuota, cp.c.id)
    )
    filas = (await session.execute(consulta)).mappings().all()
    return [
        {
            "id": f["id"],
            "tipo_documento": reglas.COMPRA if f["compra_id"] is not None else reglas.NOTA_VENTA_COMPRA,
            "documento_id": f["compra_id"] if f["compra_id"] is not None else f["nota_venta_compra_id"],
            "numero_documento": f["numero_documento"],
            "numero_cuota": f["numero_cuota"],
            "fecha_emision": f["fecha_emision"],
            "fecha_vencimiento": f["fecha_vencimiento"],
            "monto": f["monto"],
            "retencion": f["retencion"],
            "saldo": f["saldo"],
        }
        for f in filas
    ]


async def encabezado_empresa(session: AsyncSession, empresa_id: int) -> tuple[str, str | None, str | None]:
    fila = (
        await session.execute(
            select(empresas_ref.c.nombre, empresas_ref.c.ruc, empresas_ref.c.ruta_logo).where(
                empresas_ref.c.id == empresa_id
            )
        )
    ).one_or_none()
    if fila is None:
        return "", None, None
    return fila[0], fila[1], fila[2]


async def direccion_empresa(session: AsyncSession, empresa_id: int) -> str | None:
    return (
        await session.execute(select(empresas_ref.c.direccion).where(empresas_ref.c.id == empresa_id))
    ).scalar_one_or_none()


async def nombre_usuario(session: AsyncSession, usuario_id: int) -> str | None:
    return (
        await session.execute(select(usuarios_ref.c.nombre_completo).where(usuarios_ref.c.id == usuario_id))
    ).scalar_one_or_none()
