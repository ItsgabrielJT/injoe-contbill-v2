"""Recolección de datos del estado de cuenta desde los módulos públicos (solo lectura, nunca tablas ajenas)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cobros import public as cobros
from app.modules.cuentas_por_cobrar import public as cxc
from app.modules.cuentas_por_pagar import public as cxp
from app.modules.notas_credito_proveedor import public as notas_credito
from app.modules.pagos import public as pagos
from app.modules.resumen_cartera.domain.estado import ABONO_COBRO, ABONO_NOTA_CREDITO, ABONO_PAGO, AbonoEC, CuotaEC
from app.modules.resumen_cartera.domain.exceptions import TerceroNoEncontrado
from app.modules.resumen_cartera.domain.reglas import TIPO_CLIENTE, TIPO_PROVEEDOR

ESTADO_VIGENTE = "PROCESADO"  # pagos y cobros: los ANULADO no afectan el estado de cuenta


@dataclass(frozen=True)
class DatosRecolectados:
    tipo: str
    id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None
    cuotas: list[CuotaEC]
    abonos: list[AbonoEC]


def _cuotas(vigentes) -> list[CuotaEC]:
    return [
        CuotaEC(
            id=c.id,
            tipo_documento=c.tipo_documento,
            documento_id=c.documento_id,
            numero_documento=c.numero_documento,
            numero_cuota=c.numero_cuota,
            fecha_emision=c.fecha_emision,
            fecha_vencimiento=c.fecha_vencimiento,
            monto=c.monto,
            retencion=c.retencion,
        )
        for c in vigentes
    ]


async def reunir_proveedor(session: AsyncSession, tenant, proveedor_id: int) -> DatosRecolectados:
    datos = await cxp.datos_proveedor(session, tenant, proveedor_id)
    if datos is None:
        raise TerceroNoEncontrado()
    vigentes = await cxp.cuotas_vigentes_proveedor(session, tenant, proveedor_id)
    numero_cuota = {c.id: c.numero_cuota for c in vigentes}
    abonos: list[AbonoEC] = []
    if vigentes:
        ids = [c.id for c in vigentes]
        for p in await pagos.pagos_de_cuotas(session, tenant, ids):
            if p.estado != ESTADO_VIGENTE:
                continue
            abonos.append(
                AbonoEC(
                    cuota_id=p.cuota_id,
                    tipo=ABONO_PAGO,
                    fecha=p.fecha,
                    numero=f"{p.numero:09d}",
                    numero_cuota=numero_cuota.get(p.cuota_id, 0),
                    monto=p.monto,
                    documento_id=p.pago_id,
                )
            )
        for a in await notas_credito.aplicaciones_de_cuotas(session, tenant, ids):
            abonos.append(
                AbonoEC(
                    cuota_id=a.cuota_id,
                    tipo=ABONO_NOTA_CREDITO,
                    fecha=a.fecha,
                    numero=a.numero,
                    numero_cuota=numero_cuota.get(a.cuota_id, 0),
                    monto=a.monto,
                    documento_id=a.nota_id,
                )
            )
    return DatosRecolectados(
        tipo=TIPO_PROVEEDOR,
        id=datos.id,
        nombre=datos.nombre,
        identificacion=datos.identificacion,
        telefono=datos.telefono,
        correo=datos.correo,
        cuotas=_cuotas(vigentes),
        abonos=abonos,
    )


async def reunir_cliente(session: AsyncSession, tenant, cliente_id: int) -> DatosRecolectados:
    datos = await cxc.datos_cliente(session, tenant, cliente_id)
    if datos is None:
        raise TerceroNoEncontrado()
    vigentes = await cxc.cuotas_vigentes_cliente(session, tenant, cliente_id)
    numero_cuota = {c.id: c.numero_cuota for c in vigentes}
    abonos: list[AbonoEC] = []
    if vigentes:
        for c in await cobros.cobros_de_cuotas(session, tenant, [c.id for c in vigentes]):
            if c.estado != ESTADO_VIGENTE:
                continue
            abonos.append(
                AbonoEC(
                    cuota_id=c.cuota_id,
                    tipo=ABONO_COBRO,
                    fecha=c.fecha,
                    numero=f"{c.numero:09d}",
                    numero_cuota=numero_cuota.get(c.cuota_id, 0),
                    monto=c.monto,
                    documento_id=c.cobro_id,
                )
            )
    return DatosRecolectados(
        tipo=TIPO_CLIENTE,
        id=datos.id,
        nombre=datos.nombre,
        identificacion=datos.identificacion,
        telefono=datos.telefono,
        correo=datos.correo,
        cuotas=_cuotas(vigentes),
        abonos=abonos,
    )
