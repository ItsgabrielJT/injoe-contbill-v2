"""Edición del cronograma de un documento: cascada de monto o de fecha, validación y historial.

Reglas (de app/shared/domain/cuotas.py): mismo número de cuotas y mismo total, cuotas pagadas sin cambios,
monto no menor a lo pagado. Cada cambio de fecha o monto queda en cuentas_por_pagar_cambios.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from app.modules.cuentas_por_pagar.application.dto import CambioCronograma, ContextoTenant
from app.modules.cuentas_por_pagar.application.ports.repositorios import (
    CuentasPorPagarRepositorio,
    UnidadDeTrabajo,
)
from app.modules.cuentas_por_pagar.application.views import CuotaEditada, RegistroCambio
from app.modules.cuentas_por_pagar.domain import exceptions as errores
from app.modules.cuentas_por_pagar.domain import reglas
from app.shared.domain.cuotas import (
    MENSUAL,
    CronogramaInvalido,
    CuotaEditable,
    cascada_fecha,
    cascada_monto,
    validar_cronograma,
)
from app.shared.domain.dinero import redondear


class EditarCronogramaDocumento:
    def __init__(
        self,
        repo: CuentasPorPagarRepositorio,
        uow: UnidadDeTrabajo,
        ahora: Callable[[], datetime],
    ) -> None:
        self._repo = repo
        self._uow = uow
        self._ahora = ahora

    async def execute(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, cambio: CambioCronograma
    ) -> None:
        tipo = reglas.validar_tipo_documento(tipo_documento)
        if cambio.monto is None and cambio.fecha_vencimiento is None:
            raise CronogramaInvalido("INDIQUE EL NUEVO MONTO O LA NUEVA FECHA DE LA CUOTA")

        cabecera = await self._repo.cabecera(tenant, tipo, documento_id)
        if cabecera is None:
            raise errores.DocumentoNoEncontrado()
        if cabecera.estado == reglas.ESTADO_ANULADA:
            raise errores.DocumentoNoEditable()

        cuotas = await self._repo.bloquear_cuotas_documento(tenant, tipo, documento_id)
        if not cuotas:
            raise errores.DocumentoNoEditable("EL DOCUMENTO NO TIENE CUOTAS")
        if any(c.estado == reglas.ESTADO_ANULADA for c in cuotas):
            raise errores.DocumentoNoEditable("LAS CUOTAS ESTÁN ANULADAS: NO SE PUEDEN EDITAR")

        retenciones = {c.id: c.retencion for c in cuotas}
        cuotas_por_id = {c.id: c for c in cuotas}
        # El mínimo del monto es lo pagado más la retención: la retención no es saldo ni se puede bajar del monto.
        originales = [
            CuotaEditable(
                id=c.id,
                numero=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                pagado=c.pagado + c.retencion,
                bloqueada=c.estado == reglas.ESTADO_PAGADA,
            )
            for c in cuotas
        ]
        objetivo = next((c for c in originales if c.id == cambio.cuota_id), None)
        if objetivo is None:
            raise errores.CuotaNoEncontrada()

        trabajo = originales
        if cambio.monto is not None:
            trabajo = cascada_monto(trabajo, objetivo.numero, redondear(cambio.monto), cabecera.total)
        if cambio.fecha_vencimiento is not None:
            trabajo = cascada_fecha(
                trabajo,
                objetivo.numero,
                cambio.fecha_vencimiento,
                cabecera.periodicidad or MENSUAL,
            )
        for c in trabajo:
            if c.monto < retenciones[c.id]:
                raise CronogramaInvalido(
                    f"LA CUOTA {c.numero} NO PUEDE SER MENOR A SU RETENCIÓN ({retenciones[c.id]})"
                )
        pedidas = [(c.id, c.fecha_vencimiento, c.monto) for c in trabajo]
        validadas = validar_cronograma(originales, pedidas, cabecera.total)

        originales_por_id = {c.id: c for c in originales}
        editadas: list[CuotaEditada] = []
        registros: list[RegistroCambio] = []
        for nueva in validadas:
            original = originales_por_id[nueva.id]
            if nueva.fecha_vencimiento == original.fecha_vencimiento and nueva.monto == original.monto:
                continue
            retencion = retenciones[nueva.id]
            saldo = reglas.monto_pagable(nueva.monto, retencion) - cuotas_por_id[nueva.id].pagado
            editadas.append(
                CuotaEditada(
                    id=nueva.id,
                    fecha_vencimiento=nueva.fecha_vencimiento,
                    monto=nueva.monto,
                    retencion=retencion,
                    saldo=saldo,
                    estado=reglas.estado_de_cuota(nueva.monto, retencion, saldo),
                )
            )
            if nueva.fecha_vencimiento != original.fecha_vencimiento:
                registros.append(
                    _registro(nueva.id, nueva.numero, "fecha_vencimiento",
                              original.fecha_vencimiento.isoformat(), nueva.fecha_vencimiento.isoformat())
                )
            if nueva.monto != original.monto:
                registros.append(
                    _registro(nueva.id, nueva.numero, "monto", str(original.monto), str(nueva.monto))
                )

        if editadas:
            await self._repo.aplicar_cronograma(
                tenant, tipo, documento_id, editadas, registros, tenant.usuario_id, self._ahora()
            )
        await self._uow.commit()


def _registro(
    cuota_id: int, numero: int, campo: str, valor_anterior: str, valor_nuevo: str
) -> RegistroCambio:
    return RegistroCambio(
        cuota_id=cuota_id,
        numero_cuota=numero,
        campo=campo,
        valor_anterior=valor_anterior,
        valor_nuevo=valor_nuevo,
    )
