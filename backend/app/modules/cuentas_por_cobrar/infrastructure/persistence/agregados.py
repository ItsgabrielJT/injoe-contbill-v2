"""Lecturas agregadas de cuentas por cobrar para resumen de cartera y estado de cuenta (solo SELECT).

Todo filtra por empresa y punto. Las cuotas ANULADAS no cuentan en ningún agregado.
La CxC no tiene retención: la columna `retencion` sale en cero para mantener la misma forma que CxP.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import Date, Integer, Numeric, and_, case, cast, func, literal, null, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from app.modules.cuentas_por_cobrar.domain import reglas
from app.modules.cuentas_por_cobrar.infrastructure.persistence.models import (
    CuentaPorCobrarModel,
    clientes_ref,
    empresas_ref,
    facturas_ref,
    usuarios_ref,
)

CERO_NUMERICO = cast(0, Numeric(14, 2))
CERO = Decimal("0")


def subconsulta_resumen_clientes(empresa_id: int, punto_emision_id: int, hoy: date) -> Subquery:
    """Una fila por cliente con cuotas vigentes, con conteos, totales y tramos de antigüedad a `hoy`.

    Columnas: tercero_id, nombre, identificacion, telefono, correo, documentos, cuotas, total, pagado,
    retencion (siempre cero), saldo, por_vencer, vencido_1_30, vencido_31_60, vencido_61_90, vencido_mas_90.
    """
    cc = CuentaPorCobrarModel.__table__
    fecha_corte = literal(hoy, Date)
    dias = case(
        (
            and_(cc.c.saldo > 0, cc.c.fecha_vencimiento < fecha_corte),
            cast(fecha_corte - cc.c.fecha_vencimiento, Integer),
        ),
        else_=null(),
    )

    def tramo(condicion) -> Any:
        return func.sum(case((condicion, cc.c.saldo), else_=CERO_NUMERICO))

    nombre = func.coalesce(func.nullif(clientes_ref.c.razon_social, ""), clientes_ref.c.nombres)
    return (
        select(
            cc.c.cliente_id.label("tercero_id"),
            nombre.label("nombre"),
            clientes_ref.c.identificacion.label("identificacion"),
            clientes_ref.c.telefono_fiscal.label("telefono"),
            clientes_ref.c.correo_fiscal.label("correo"),
            func.count(func.distinct(cc.c.factura_id)).label("documentos"),
            func.count(cc.c.id).label("cuotas"),
            func.sum(cc.c.monto).label("total"),
            func.sum(cc.c.monto - cc.c.saldo).label("pagado"),
            cast(0, Numeric(14, 2)).label("retencion"),
            func.sum(cc.c.saldo).label("saldo"),
            tramo(dias.is_(None)).label("por_vencer"),
            tramo(and_(dias >= 1, dias <= 30)).label("vencido_1_30"),
            tramo(and_(dias >= 31, dias <= 60)).label("vencido_31_60"),
            tramo(and_(dias >= 61, dias <= 90)).label("vencido_61_90"),
            tramo(dias >= 91).label("vencido_mas_90"),
        )
        .select_from(
            cc.outerjoin(
                clientes_ref,
                and_(clientes_ref.c.id == cc.c.cliente_id, clientes_ref.c.empresa_id == empresa_id),
            )
        )
        .where(
            cc.c.empresa_id == empresa_id,
            cc.c.punto_emision_id == punto_emision_id,
            cc.c.eliminado_en.is_(None),
            cc.c.estado != reglas.ESTADO_ANULADA,
        )
        .group_by(
            cc.c.cliente_id,
            clientes_ref.c.razon_social,
            clientes_ref.c.nombres,
            clientes_ref.c.identificacion,
            clientes_ref.c.telefono_fiscal,
            clientes_ref.c.correo_fiscal,
        )
        .subquery("resumen_clientes")
    )


async def datos_cliente(session: AsyncSession, empresa_id: int, cliente_id: int) -> dict | None:
    fila = (
        await session.execute(
            select(
                clientes_ref.c.id,
                func.coalesce(func.nullif(clientes_ref.c.razon_social, ""), clientes_ref.c.nombres),
                clientes_ref.c.identificacion,
                clientes_ref.c.telefono_fiscal,
                clientes_ref.c.correo_fiscal,
            ).where(clientes_ref.c.id == cliente_id, clientes_ref.c.empresa_id == empresa_id)
        )
    ).one_or_none()
    if fila is None:
        return None
    return {"id": fila[0], "nombre": fila[1] or "", "identificacion": fila[2] or "", "telefono": fila[3], "correo": fila[4]}


async def cuotas_vigentes_cliente(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, cliente_id: int
) -> list[dict]:
    """Cuotas no anuladas de un cliente con su factura."""
    cc = CuentaPorCobrarModel.__table__
    consulta = (
        select(
            cc.c.id,
            cc.c.factura_id,
            facturas_ref.c.numero.label("numero_documento"),
            cc.c.numero_cuota,
            cc.c.fecha_emision,
            cc.c.fecha_vencimiento,
            cc.c.monto,
            cc.c.saldo,
        )
        .select_from(cc.outerjoin(facturas_ref, and_(facturas_ref.c.id == cc.c.factura_id, facturas_ref.c.empresa_id == empresa_id)))
        .where(
            cc.c.empresa_id == empresa_id,
            cc.c.punto_emision_id == punto_emision_id,
            cc.c.eliminado_en.is_(None),
            cc.c.cliente_id == cliente_id,
            cc.c.estado != reglas.ESTADO_ANULADA,
        )
        .order_by(cc.c.fecha_emision, cc.c.factura_id, cc.c.numero_cuota, cc.c.id)
    )
    filas = (await session.execute(consulta)).mappings().all()
    return [
        {
            "id": f["id"],
            "tipo_documento": reglas.FACTURA,
            "documento_id": f["factura_id"],
            "numero_documento": f["numero_documento"],
            "numero_cuota": f["numero_cuota"],
            "fecha_emision": f["fecha_emision"],
            "fecha_vencimiento": f["fecha_vencimiento"],
            "monto": f["monto"],
            "retencion": CERO,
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


async def nombre_usuario(session: AsyncSession, usuario_id: int) -> str | None:
    return (
        await session.execute(select(usuarios_ref.c.nombre_completo).where(usuarios_ref.c.id == usuario_id))
    ).scalar_one_or_none()
