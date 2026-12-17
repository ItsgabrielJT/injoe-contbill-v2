"""Parser del TXT de comprobantes recibidos del SRI. Dominio puro: recibe bytes, devuelve filas.

Cabecera tab-separada obligatoria (12 columnas); fechas dd/mm/yyyy (o dd/mm/yyyy HH:MM:SS); decimales con punto,
incluido ".77". Las líneas vacías se ignoran. Tamaño máximo 2 MB. Codificación UTF-8 o Latin-1 (cp1252).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.modules.comprobantes_recibidos.domain.exceptions import ArchivoSuperaLimite, TxtDemasiadasLineas, TxtInvalido

MAX_TXT_BYTES = 2 * 1024 * 1024
MAX_LINEAS_DATOS = 5000
CABECERA = (
    "RUC_EMISOR",
    "RAZON_SOCIAL_EMISOR",
    "TIPO_COMPROBANTE",
    "SERIE_COMPROBANTE",
    "CLAVE_ACCESO",
    "FECHA_AUTORIZACION",
    "FECHA_EMISION",
    "IDENTIFICACION_RECEPTOR",
    "VALOR_SIN_IMPUESTOS",
    "IVA",
    "IMPORTE_TOTAL",
    "NUMERO_DOCUMENTO_MODIFICADO",
)
_CAMPOS = len(CABECERA)


@dataclass(frozen=True)
class FilaTxt:
    numero_linea: int
    ruc_emisor: str
    razon_social_emisor: str
    tipo_comprobante: str
    serie_comprobante: str
    clave_acceso: str
    fecha_autorizacion: datetime | None
    fecha_emision: date
    identificacion_receptor: str
    valor_sin_impuestos: Decimal
    iva: Decimal
    importe_total: Decimal
    numero_documento_modificado: str | None


def parsear_txt(data: bytes) -> list[FilaTxt]:
    if len(data) > MAX_TXT_BYTES:
        raise ArchivoSuperaLimite()
    texto = _decodificar(data)
    lineas = [(numero, bruto) for numero, bruto in enumerate(texto.splitlines(), start=1) if bruto.strip()]
    if not lineas:
        raise TxtInvalido()
    _, cabecera_bruta = lineas[0]
    if _columnas(cabecera_bruta) != CABECERA:
        raise TxtInvalido()
    if len(lineas) - 1 > MAX_LINEAS_DATOS:
        raise TxtDemasiadasLineas()
    return [_fila(numero, bruto) for numero, bruto in lineas[1:]]


def _decodificar(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise TxtInvalido() from exc


def _columnas(bruta: str) -> tuple[str, ...]:
    valores = [parte.strip().upper() for parte in bruta.rstrip("\r\n").split("\t")]
    while valores and valores[-1] == "":
        valores.pop()
    return tuple(valores)


def _fila(numero: int, bruta: str) -> FilaTxt:
    partes = [parte.strip() for parte in bruta.rstrip("\r\n").split("\t")]
    if len(partes) < _CAMPOS - 1:
        raise TxtInvalido()
    partes = (partes + [""] * _CAMPOS)[:_CAMPOS]
    (ruc, razon, tipo, serie, clave, fecha_auth, fecha_emision, receptor,
     valor_raw, iva_raw, total_raw, modificado) = partes
    return FilaTxt(
        numero_linea=numero,
        ruc_emisor=ruc,
        razon_social_emisor=razon,
        tipo_comprobante=tipo,
        serie_comprobante=serie,
        clave_acceso=clave,
        fecha_autorizacion=_fecha_hora(fecha_auth),
        fecha_emision=_fecha(fecha_emision),
        identificacion_receptor=receptor,
        valor_sin_impuestos=_decimal(valor_raw),
        iva=_decimal(iva_raw),
        importe_total=_decimal(total_raw),
        numero_documento_modificado=modificado or None,
    )


def _fecha(raw: str) -> date:
    try:
        return datetime.strptime(raw, "%d/%m/%Y").date()
    except ValueError as exc:
        raise TxtInvalido() from exc


def _fecha_hora(raw: str) -> datetime | None:
    if not raw:
        return None
    for formato in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, formato)
        except ValueError:
            continue
    raise TxtInvalido()


def _decimal(raw: str) -> Decimal:
    if not raw:
        return Decimal("0")
    try:
        valor = Decimal(raw)
    except InvalidOperation as exc:
        raise TxtInvalido() from exc
    if not valor.is_finite():
        raise TxtInvalido()
    return valor
