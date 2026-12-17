"""Traduce condiciones validadas a expresiones SQLAlchemy. Todo valor entra como parámetro enlazado, nunca como texto SQL."""

from __future__ import annotations

import math
import operator
import re
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy.sql.elements import ColumnElement

from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import OPERADORES_POR_TIPO, CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, ListaBlanca

MAX_LONGITUD_TEXTO = 200
MAX_VALORES_LISTA = 50
CARACTER_ESCAPE_LIKE = "\\"
MAX_DIGITOS_ENTEROS = 15  # |n| < 10**15: se comprueba con adjusted() para no desbordar el contexto Decimal
MAX_DECIMALES = 6

_FECHA_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# Controles (incluido NUL) y sustitutos Unicode sueltos: PostgreSQL y el driver los rechazan.
_TEXTO_NO_SEGURO = re.compile("[\x00-\x1f\x7f\ud800-\udfff]")
_OPERADORES_NUMERICOS: dict[str, Callable[[Any, Any], Any]] = {
    "eq": operator.eq,
    "ne": operator.ne,
    "gt": operator.gt,
    "gte": operator.ge,
    "lt": operator.lt,
    "lte": operator.le,
}


def construir_condiciones(condiciones: Sequence[CondicionFiltro], lista: ListaBlanca) -> list[ColumnElement]:
    """Valida cada condición contra la lista blanca y devuelve expresiones para combinar con AND."""
    return [_construir_una(condicion, lista) for condicion in condiciones]


def _construir_una(condicion: CondicionFiltro, lista: ListaBlanca) -> ColumnElement:
    campo = lista.get(condicion.field)
    if campo is None:
        raise ErrorFiltroAvanzado(f"Filtro no permitido: campo '{condicion.field}'")
    operador = condicion.op
    if operador not in OPERADORES_POR_TIPO[campo.tipo]:
        raise ErrorFiltroAvanzado(f"Operador '{operador}' no válido para el campo '{campo.nombre}'")
    if operador == "empty":
        return _vacio(campo, negar=False)
    if operador == "not_empty":
        return _vacio(campo, negar=True)
    if campo.tipo == "text":
        return _condicion_texto(campo, operador, condicion.value)
    if campo.tipo == "number":
        return _condicion_numero(campo, operador, condicion.value)
    if campo.tipo == "date":
        return _condicion_fecha(campo, operador, condicion.value)
    return _condicion_enum(campo, operador, condicion.value)


def _invalido(campo: CampoFiltro, detalle: str) -> ErrorFiltroAvanzado:
    return ErrorFiltroAvanzado(f"Valor inválido para el campo '{campo.nombre}': {detalle}")


def escapar_like(valor: str) -> str:
    """Escapa el carácter de escape y los comodines de LIKE para buscarlos literalmente."""
    return valor.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _vacio(campo: CampoFiltro, negar: bool) -> ColumnElement:
    expresion = campo.expresion
    if campo.tipo == "text":
        if negar:
            return and_(expresion.is_not(None), func.trim(expresion) != "")
        return or_(expresion.is_(None), func.trim(expresion) == "")
    return expresion.is_not(None) if negar else expresion.is_(None)


# ---------- texto ----------

def _valor_texto(campo: CampoFiltro, valor: Any) -> str:
    if not isinstance(valor, str):
        raise _invalido(campo, "debe ser texto")
    texto = valor.strip()
    if not texto:
        raise _invalido(campo, "no puede estar vacío")
    if len(texto) > MAX_LONGITUD_TEXTO:
        raise _invalido(campo, f"máximo {MAX_LONGITUD_TEXTO} caracteres")
    if _TEXTO_NO_SEGURO.search(texto):
        raise _invalido(campo, "contiene caracteres no permitidos")
    return texto


def _condicion_texto(campo: CampoFiltro, operador: str, valor: Any) -> ColumnElement:
    expresion = campo.expresion
    mayusculas = func.upper(expresion)
    texto = _valor_texto(campo, valor).upper()
    if operador == "eq":
        return mayusculas == texto
    patron = escapar_like(texto)
    if operador == "contains":
        return mayusculas.like(f"%{patron}%", escape=CARACTER_ESCAPE_LIKE)
    if operador == "not_contains":
        return or_(expresion.is_(None), ~mayusculas.like(f"%{patron}%", escape=CARACTER_ESCAPE_LIKE))
    if operador == "starts_with":
        return mayusculas.like(f"{patron}%", escape=CARACTER_ESCAPE_LIKE)
    return mayusculas.like(f"%{patron}", escape=CARACTER_ESCAPE_LIKE)  # ends_with


# ---------- número ----------

def _valor_numero(campo: CampoFiltro, valor: Any) -> Decimal:
    numero = _numero_desde(campo, valor)
    if numero.adjusted() >= MAX_DIGITOS_ENTEROS:
        raise _invalido(campo, "valor numérico fuera de rango")
    if numero.as_tuple().exponent < -MAX_DECIMALES:
        raise _invalido(campo, f"máximo {MAX_DECIMALES} decimales")
    return numero


def _numero_desde(campo: CampoFiltro, valor: Any) -> Decimal:
    if isinstance(valor, bool):
        raise _invalido(campo, "debe ser un número")
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, float):
        if not math.isfinite(valor):
            raise _invalido(campo, "debe ser un número finito")
        return Decimal(str(valor))
    if isinstance(valor, str):
        try:
            numero = Decimal(valor.strip())
        except InvalidOperation as exc:
            raise _invalido(campo, "debe ser un número") from exc
        if not numero.is_finite():
            raise _invalido(campo, "debe ser un número finito")
        return numero
    raise _invalido(campo, "debe ser un número")


def _condicion_numero(campo: CampoFiltro, operador: str, valor: Any) -> ColumnElement:
    expresion = campo.expresion
    if operador == "between":
        desde, hasta = _par(campo, valor, _valor_numero)
        return expresion.between(desde, hasta)
    return _OPERADORES_NUMERICOS[operador](expresion, _valor_numero(campo, valor))


# ---------- fecha ----------

def _valor_fecha(campo: CampoFiltro, valor: Any) -> date:
    if not isinstance(valor, str) or not _FECHA_ISO.fullmatch(valor):
        raise _invalido(campo, "debe tener formato AAAA-MM-DD")
    try:
        return date.fromisoformat(valor)
    except ValueError as exc:
        raise _invalido(campo, "fecha no válida") from exc


def _condicion_fecha(campo: CampoFiltro, operador: str, valor: Any) -> ColumnElement:
    expresion = campo.expresion
    if operador == "between":
        desde, hasta = _par(campo, valor, _valor_fecha)
        return expresion.between(desde, hasta)
    dia = _valor_fecha(campo, valor)
    if operador == "eq":
        return expresion == dia
    if operador == "before":
        return expresion < dia
    return expresion > dia  # after


def _par(campo: CampoFiltro, valor: Any, convertir: Callable[[CampoFiltro, Any], Any]) -> tuple[Any, Any]:
    if not isinstance(valor, list) or len(valor) != 2:
        raise _invalido(campo, "debe ser una lista de dos valores [desde, hasta]")
    desde = convertir(campo, valor[0])
    hasta = convertir(campo, valor[1])
    if desde > hasta:
        raise _invalido(campo, "el valor inicial no puede ser mayor que el final")
    return desde, hasta


# ---------- enumeración ----------

def _valor_enum(campo: CampoFiltro, valor: Any) -> str:
    if not isinstance(valor, str):
        raise _invalido(campo, "debe ser texto")
    if not valor:
        raise _invalido(campo, "no puede estar vacío")
    if len(valor) > MAX_LONGITUD_TEXTO:
        raise _invalido(campo, f"máximo {MAX_LONGITUD_TEXTO} caracteres")
    if campo.opciones and valor not in campo.opciones:
        raise _invalido(campo, "valor no permitido")
    return valor


def _condicion_enum(campo: CampoFiltro, operador: str, valor: Any) -> ColumnElement:
    expresion = campo.expresion
    if operador == "in":
        if not isinstance(valor, list) or not valor:
            raise _invalido(campo, "debe ser una lista no vacía")
        if len(valor) > MAX_VALORES_LISTA:
            raise _invalido(campo, f"máximo {MAX_VALORES_LISTA} valores")
        return expresion.in_([_valor_enum(campo, item) for item in valor])
    item = _valor_enum(campo, valor)
    if operador == "is":
        return expresion == item
    return or_(expresion.is_(None), expresion != item)  # is_not
