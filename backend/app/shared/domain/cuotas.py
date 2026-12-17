"""Cronograma de cuotas y su edición (funciones puras, sin BD ni FastAPI).

- Cuotas <= 1: una sola cuota por el total en la fecha base.
- MENSUAL: mismo día del mes; si el mes no lo tiene, último día. Siempre se calcula desde la fecha base original.
- SEMANAL: +7 días por cuota.
- Montos: HALF_UP a 2 decimales; la última cuota absorbe los centavos. Ninguna cuota queda <= 0.

Edición: la cascada de monto reparte el restante entre las cuotas siguientes no bloqueadas; la cascada de fecha
arrastra las siguientes con la misma regla de periodicidad; validar_cronograma exige conservar número de cuotas
y total, y respeta las cuotas pagadas.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import NamedTuple

from app.shared.domain.dinero import CERO, a_decimal, formatear, redondear
from app.shared.domain.exceptions import ErrorDeDominio

MENSUAL = "MENSUAL"
SEMANAL = "SEMANAL"
PERIODICIDADES = (MENSUAL, SEMANAL)
DIAS_SEMANA = 7


class CronogramaInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "Cronograma de cuotas inválido") -> None:
        super().__init__(mensaje)


class CuotaPagadaBloqueada(ErrorDeDominio):
    def __init__(self, numero: int) -> None:
        super().__init__(f"La cuota {numero} ya está pagada y no puede cambiar")
        self.numero = numero


class CuotaBajoLoPagado(ErrorDeDominio):
    def __init__(self, numero: int, pagado: Decimal) -> None:
        super().__init__(
            f"EL MONTO DE LA CUOTA {numero} NO PUEDE SER MENOR A {formatear(pagado, '$')} (PAGADO + RETENCIÓN)"
        )
        self.numero = numero
        self.pagado = pagado


class MontoNoCuadra(ErrorDeDominio):
    def __init__(self, total_cuotas: Decimal, total: Decimal) -> None:
        super().__init__(f"La suma de las cuotas ({total_cuotas}) no coincide con el total ({total})")
        self.total_cuotas = total_cuotas
        self.total = total


class Cuota(NamedTuple):
    numero: int
    fecha_vencimiento: date
    monto: Decimal


@dataclass(frozen=True)
class CuotaEditable:
    id: int
    numero: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    bloqueada: bool  # True si la cuota está PAGADA: conserva monto y fecha


def _validar_periodicidad(periodicidad: str) -> None:
    if periodicidad not in PERIODICIDADES:
        raise CronogramaInvalido(f"Periodicidad no válida: {periodicidad}")


def fecha_mensual(fecha_base: date, desplazamiento: int) -> date:
    """Mismo día del mes desplazado `desplazamiento` meses, con ajuste al último día del mes."""
    indice_mes = fecha_base.month - 1 + desplazamiento
    anio = fecha_base.year + indice_mes // 12
    mes = indice_mes % 12 + 1
    ultimo_dia = calendar.monthrange(anio, mes)[1]
    return date(anio, mes, min(fecha_base.day, ultimo_dia))


def fecha_cuota(fecha_base: date, desplazamiento: int, periodicidad: str) -> date:
    _validar_periodicidad(periodicidad)
    if periodicidad == SEMANAL:
        return fecha_base + timedelta(days=DIAS_SEMANA * desplazamiento)
    return fecha_mensual(fecha_base, desplazamiento)


def construir_cronograma(total: object, cuotas: int, fecha_base: date, periodicidad: str) -> list[Cuota]:
    """Cronograma (número, fecha de vencimiento, monto). Con cuotas <= 1, una sola cuota por el total."""
    _validar_periodicidad(periodicidad)
    monto_total = redondear(a_decimal(total))
    if monto_total <= CERO:
        raise CronogramaInvalido("El total debe ser mayor que cero")
    if cuotas <= 1:
        return [Cuota(numero=1, fecha_vencimiento=fecha_base, monto=monto_total)]

    monto_regular = redondear(monto_total / cuotas)
    acumulado = CERO
    cronograma: list[Cuota] = []
    for indice in range(cuotas):
        numero = indice + 1
        monto = monto_regular if numero < cuotas else monto_total - acumulado
        if monto <= CERO:
            raise CronogramaInvalido("El total no alcanza para tantas cuotas: alguna cuota quedaría en cero o negativa")
        acumulado += monto
        cronograma.append(
            Cuota(numero=numero, fecha_vencimiento=fecha_cuota(fecha_base, indice, periodicidad), monto=monto)
        )
    return cronograma


def _ordenadas(cuotas: list[CuotaEditable]) -> list[CuotaEditable]:
    return sorted(cuotas, key=lambda cuota: cuota.numero)


def cascada_monto(
    cuotas: list[CuotaEditable],
    numero: int,
    nuevo_monto: Decimal,
    total: Decimal,
) -> list[CuotaEditable]:
    """Cambia el monto de la cuota `numero`; el restante se reparte entre las siguientes no bloqueadas."""
    ordenadas = _ordenadas(cuotas)
    if not any(cuota.numero == numero for cuota in ordenadas):
        raise CronogramaInvalido(f"No existe la cuota {numero}")
    antes = sum((cuota.monto for cuota in ordenadas if cuota.numero < numero), CERO)
    bloqueadas_despues = sum(
        (cuota.monto for cuota in ordenadas if cuota.numero > numero and cuota.bloqueada), CERO
    )
    restante = total - antes - nuevo_monto - bloqueadas_despues
    if restante < CERO:
        raise CronogramaInvalido("El restante de las cuotas no puede ser negativo")

    libres = [cuota for cuota in ordenadas if cuota.numero > numero and not cuota.bloqueada]
    repartos: dict[int, Decimal] = {}
    if libres:
        base = redondear(restante / len(libres))
        for indice, cuota in enumerate(libres):
            es_ultima = indice == len(libres) - 1
            repartos[cuota.numero] = restante - base * (len(libres) - 1) if es_ultima else base

    resultado: list[CuotaEditable] = []
    for cuota in ordenadas:
        if cuota.numero == numero:
            resultado.append(replace(cuota, monto=nuevo_monto))
        elif cuota.numero in repartos:
            resultado.append(replace(cuota, monto=repartos[cuota.numero]))
        else:
            resultado.append(cuota)
    return resultado


def cascada_fecha(
    cuotas: list[CuotaEditable],
    numero: int,
    nueva_fecha: date,
    periodicidad: str,
) -> list[CuotaEditable]:
    """Cambia la fecha de la cuota `numero` y arrastra las siguientes no bloqueadas desde la nueva fecha."""
    _validar_periodicidad(periodicidad)
    if not any(cuota.numero == numero for cuota in cuotas):
        raise CronogramaInvalido(f"No existe la cuota {numero}")
    resultado: list[CuotaEditable] = []
    for cuota in _ordenadas(cuotas):
        if cuota.numero < numero or cuota.bloqueada:
            resultado.append(cuota)
        elif cuota.numero == numero:
            resultado.append(replace(cuota, fecha_vencimiento=nueva_fecha))
        else:
            desplazamiento = cuota.numero - numero
            resultado.append(
                replace(cuota, fecha_vencimiento=fecha_cuota(nueva_fecha, desplazamiento, periodicidad))
            )
    return resultado


def validar_cronograma(
    originales: list[CuotaEditable],
    pedidas: list[tuple[int, date, Decimal]],
    total: Decimal,
) -> list[CuotaEditable]:
    """Valida el cronograma pedido (id, fecha, monto por cuota) frente al original.

    Reglas: mismo número de cuotas y mismos ids; cuotas pagadas sin cambios; monto no negativo;
    monto >= pagado solo si el monto cambió; suma de montos igual al total. Devuelve las cuotas ordenadas.
    """
    if len(pedidas) != len(originales):
        raise CronogramaInvalido("El número de cuotas no puede cambiar")
    pedidas_por_id = {entrada[0]: entrada for entrada in pedidas}
    ids_originales = {cuota.id for cuota in originales}
    if len(pedidas_por_id) != len(pedidas) or set(pedidas_por_id) != ids_originales:
        raise CronogramaInvalido("El número de cuotas no puede cambiar")

    validadas: list[CuotaEditable] = []
    for cuota in _ordenadas(originales):
        _, nueva_fecha, nuevo_monto = pedidas_por_id[cuota.id]
        if cuota.bloqueada and (nueva_fecha != cuota.fecha_vencimiento or nuevo_monto != cuota.monto):
            raise CuotaPagadaBloqueada(cuota.numero)
        if nuevo_monto < CERO:
            raise CronogramaInvalido(f"El monto de la cuota {cuota.numero} no puede ser negativo")
        if nuevo_monto != cuota.monto and nuevo_monto < cuota.pagado:
            raise CuotaBajoLoPagado(cuota.numero, cuota.pagado)
        validadas.append(replace(cuota, fecha_vencimiento=nueva_fecha, monto=nuevo_monto))

    suma = sum((cuota.monto for cuota in validadas), CERO)
    if suma != total:
        raise MontoNoCuadra(suma, total)
    return validadas
