"""Creación del cronograma de cuotas de una factura (núcleo compartido por facturación, anteriores y public).

Idempotente: si la factura ya tiene cuotas vigentes, devuelve esas. Bloquea la factura (FOR UPDATE) antes de
mirar si ya tiene cuotas, para que dos llamadas simultáneas no dupliquen el cronograma.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar.domain import exceptions as errores
from app.modules.cuentas_por_cobrar.domain import reglas
from app.modules.cuentas_por_cobrar.infrastructure.persistence.models import CuentaPorCobrarModel
from app.shared.domain.cuotas import construir_cronograma


async def crear_cuotas_factura(
    repo,
    tenant: ContextoTenant,
    *,
    factura_id: int,
    total: Decimal,
    fecha_emision: date,
    fecha_base: date,
    cuotas: int,
    periodicidad: str,
    ahora: datetime,
) -> list[CuentaPorCobrarModel]:
    bloqueada = await repo.bloquear_factura(tenant, factura_id)
    if bloqueada is None:
        raise errores.DocumentoNoEncontrado("LA FACTURA NO EXISTE O NO TIENE CLIENTE: NO GENERA CUENTAS POR COBRAR")
    cliente_id, numero = bloqueada
    existentes = await repo.cuotas_documento_orm(tenant, factura_id)
    if existentes:
        return existentes

    cronograma = construir_cronograma(total, cuotas, fecha_base, periodicidad)
    filas = [
        CuentaPorCobrarModel(
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            cliente_id=cliente_id,
            factura_id=factura_id,
            numero_recibo=numero,
            numero_cuota=cuota.numero,
            fecha_emision=fecha_emision,
            fecha_vencimiento=cuota.fecha_vencimiento,
            monto=cuota.monto,
            saldo=cuota.monto,
            estado=reglas.ESTADO_PENDIENTE,
            moneda="USD",
            creado_por=tenant.usuario_id,
            creado_en=ahora,
        )
        for cuota in cronograma
    ]
    await repo.insertar(filas)
    await repo.marcar_cuentas_generadas(tenant, factura_id, ahora)
    return filas
