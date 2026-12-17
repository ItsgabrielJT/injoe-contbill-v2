"""Reglas puras de los catálogos: normalización, validación y claves únicas. Sin frameworks."""

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.catalogos.domain.entities import Catalogo
from app.modules.catalogos.domain.exceptions import DatosInvalidos
from app.modules.cobros.domain.reglas import CODIGO_EFECTIVO, CODIGOS_CUENTA_BANCARIA

PERIODICIDADES = ("MENSUAL", "SEMANAL")
TIPOS_CUENTA = ("AHORROS", "CORRIENTE")
TIPOS_RETENCION = ("RENTA", "IVA")
PATRON_CODIGO_GRUPO = re.compile(r"^PRV-(\d+)$")

# Formas de pago creadas por el sistema: no se puede cambiar su código, desactivarlas ni eliminarlas.
# Mismos códigos que cobros/pagos usan para decidir efectivo y cuenta bancaria.
CODIGOS_SISTEMA = frozenset({CODIGO_EFECTIVO}) | CODIGOS_CUENTA_BANCARIA

_LIMITE_SALDO = Decimal("1000000000000")
_ENTERO_MAXIMO = 2_147_483_647

CAMPOS_EDITABLES: dict[Catalogo, tuple[str, ...]] = {
    Catalogo.TIPOS_CREDITO: ("nombre", "cuotas", "periodicidad", "orden", "aplica_venta", "aplica_compra"),
    Catalogo.GRUPOS_PROVEEDOR: ("nombre", "descripcion"),
    Catalogo.BANCOS: ("nombre",),
    Catalogo.CUENTAS_BANCARIAS: ("banco_id", "numero_cuenta", "tipo", "saldo"),
    Catalogo.TIPOS_RETENCION: ("tipo", "codigo_sri", "porcentaje", "nombre"),
    Catalogo.FORMAS_PAGO: ("codigo", "nombre", "descripcion", "forma_pago_sri_id", "aplica_venta", "aplica_compra"),
}

CAMPOS_LECTURA: dict[Catalogo, tuple[str, ...]] = {
    **CAMPOS_EDITABLES,
    Catalogo.GRUPOS_PROVEEDOR: ("codigo",) + CAMPOS_EDITABLES[Catalogo.GRUPOS_PROVEEDOR],
}


def es_forma_sistema(codigo: str | None) -> bool:
    return (codigo or "").strip().upper() in CODIGOS_SISTEMA


CAMPOS_PROTEGIDOS_FORMA_SISTEMA = ("codigo", "forma_pago_sri_id", "aplica_venta", "aplica_compra")


def cambia_campos_protegidos_forma_sistema(actual: dict[str, Any], nuevos: dict[str, Any]) -> bool:
    """True si una forma del sistema intenta cambiar código, código SRI o aplicabilidad.
    Compara valores ya normalizados (código en MAYÚSCULAS, booleanos y enteros tipados)."""
    return any(actual.get(campo) != nuevos.get(campo) for campo in CAMPOS_PROTEGIDOS_FORMA_SISTEMA)


def codigo_grupo(numero: int) -> str:
    return f"PRV-{numero:04d}"


def numero_de_codigo_grupo(codigo: str) -> int | None:
    coincidencia = PATRON_CODIGO_GRUPO.match(codigo or "")
    return int(coincidencia.group(1)) if coincidencia else None


def _texto(datos: dict[str, Any], campo: str, maximo: int, requerido: bool = False) -> str | None:
    valor = datos.get(campo)
    texto = str(valor).strip() if valor is not None else ""
    if not texto:
        if requerido:
            raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} es obligatorio")
        return None
    if len(texto) > maximo:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} supera {maximo} caracteres")
    return texto.upper()


def _opcion(datos: dict[str, Any], campo: str, opciones: tuple[str, ...]) -> str:
    texto = _texto(datos, campo, 20, requerido=True)
    if texto not in opciones:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} debe ser uno de: {', '.join(opciones)}")
    return texto


def _entero(
    datos: dict[str, Any],
    campo: str,
    minimo: int,
    maximo: int,
    requerido: bool = False,
    defecto: int | None = None,
) -> int:
    valor = datos.get(campo)
    if valor is None or valor == "":
        if requerido:
            raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} es obligatorio")
        return defecto if defecto is not None else 0
    if isinstance(valor, bool):
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} debe ser un número entero")
    try:
        numero = int(valor)
    except (TypeError, ValueError) as exc:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} debe ser un número entero") from exc
    if not minimo <= numero <= maximo:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} debe estar entre {minimo} y {maximo}")
    return numero


def _decimal(
    datos: dict[str, Any],
    campo: str,
    minimo: Decimal,
    maximo: Decimal,
    requerido: bool = False,
    defecto: Decimal | None = None,
) -> Decimal:
    valor = datos.get(campo)
    if valor is None or valor == "":
        if requerido:
            raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} es obligatorio")
        return defecto if defecto is not None else Decimal("0")
    try:
        numero = Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} debe ser un número") from exc
    if not numero.is_finite() or not minimo <= numero <= maximo:
        raise DatosInvalidos(f"El campo {campo.replace('_', ' ')} fuera de rango")
    return numero


def _bool(datos: dict[str, Any], campo: str, defecto: bool) -> bool:
    valor = datos.get(campo)
    return defecto if valor is None else bool(valor)


def normalizar(catalogo: Catalogo, datos: dict[str, Any]) -> dict[str, Any]:
    """Devuelve solo los campos de valor, en MAYÚSCULAS, validados. Lanza DatosInvalidos."""
    if catalogo is Catalogo.TIPOS_CREDITO:
        return {
            "nombre": _texto(datos, "nombre", 100, requerido=True),
            "cuotas": _entero(datos, "cuotas", 1, 360, requerido=True),
            "periodicidad": _opcion(datos, "periodicidad", PERIODICIDADES),
            "orden": _entero(datos, "orden", 0, 9999, defecto=0),
            "aplica_venta": _bool(datos, "aplica_venta", True),
            "aplica_compra": _bool(datos, "aplica_compra", True),
        }
    if catalogo is Catalogo.GRUPOS_PROVEEDOR:
        return {
            "nombre": _texto(datos, "nombre", 150, requerido=True),
            "descripcion": _texto(datos, "descripcion", 1000),
        }
    if catalogo is Catalogo.BANCOS:
        return {"nombre": _texto(datos, "nombre", 150, requerido=True)}
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        return {
            "banco_id": _entero(datos, "banco_id", 1, _ENTERO_MAXIMO, requerido=True),
            "numero_cuenta": _texto(datos, "numero_cuenta", 50, requerido=True),
            "tipo": _opcion(datos, "tipo", TIPOS_CUENTA),
            "saldo": _decimal(datos, "saldo", -_LIMITE_SALDO, _LIMITE_SALDO, defecto=Decimal("0")),
        }
    if catalogo is Catalogo.TIPOS_RETENCION:
        return {
            "tipo": _opcion(datos, "tipo", TIPOS_RETENCION),
            "codigo_sri": _texto(datos, "codigo_sri", 10, requerido=True),
            "porcentaje": _decimal(datos, "porcentaje", Decimal("0"), Decimal("100"), requerido=True),
            "nombre": _texto(datos, "nombre", 255, requerido=True),
        }
    if catalogo is Catalogo.FORMAS_PAGO:
        if datos.get("forma_pago_sri_id") in (None, ""):
            raise DatosInvalidos("La forma de pago SRI es obligatoria")
        return {
            "codigo": _texto(datos, "codigo", 30, requerido=True),
            "nombre": _texto(datos, "nombre", 100, requerido=True),
            "descripcion": _texto(datos, "descripcion", 250),
            "forma_pago_sri_id": _entero(datos, "forma_pago_sri_id", 1, _ENTERO_MAXIMO, requerido=True),
            "aplica_venta": _bool(datos, "aplica_venta", True),
            "aplica_compra": _bool(datos, "aplica_compra", True),
        }
    raise DatosInvalidos("Catálogo no soportado")


def clave_unica(catalogo: Catalogo, valores: dict[str, Any]) -> dict[str, Any] | None:
    """Campos que no pueden repetirse dentro del mismo punto (solo para registros activos)."""
    if catalogo is Catalogo.TIPOS_CREDITO or catalogo is Catalogo.BANCOS:
        return {"nombre": valores["nombre"]}
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        return {"banco_id": valores["banco_id"], "numero_cuenta": valores["numero_cuenta"]}
    if catalogo is Catalogo.TIPOS_RETENCION:
        return {"tipo": valores["tipo"], "codigo_sri": valores["codigo_sri"], "porcentaje": valores["porcentaje"]}
    if catalogo is Catalogo.FORMAS_PAGO:
        return {"codigo": valores["codigo"]}
    return None
