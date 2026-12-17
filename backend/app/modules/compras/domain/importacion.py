"""Lectura pura de comprobantes de compra: XML de factura electrónica SRI (plano o envuelto en autorización) y RIDE PDF.

Sin acceso a base de datos. Nunca resuelve entidades: solo extrae datos del archivo.
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import PurePath

from app.modules.compras.domain.exceptions import (
    ArchivoExcedeLimite,
    ArchivoNoSoportado,
    RideIlegible,
    XmlInseguro,
    XmlInvalido,
)

LIMITE_ARCHIVO_BYTES = 2 * 1024 * 1024
ZONA_ECUADOR = timezone(timedelta(hours=-5))
CERO = Decimal("0")
DOS_DECIMALES = Decimal("0.01")
SEIS_DECIMALES = Decimal("0.000001")

# codigoPorcentaje del impuesto IVA (codigo 2 del SRI) → tipo_impuesto del proyecto.
TIPOS_IVA = {"0": "0", "4": "15", "5": "5", "6": "no_objeto", "7": "exento_iva"}
CODIGO_IVA = "2"

CLAVE_PATRON = re.compile(r"(?<!\d)\d{49}(?!\d)")
NUMERO_PATRON = re.compile(r"(?<!\d)(\d{3})\s*-\s*(\d{3})\s*-\s*(\d{9})(?!\d)")
RUC_RIDE_PATRON = re.compile(r"RUC:?\s*(\d{13})(?!\d)")
FECHA_RIDE_PATRON = re.compile(r"FECHA DE EMISI[ÓO]N:?\s*(\d{2}/\d{2}/\d{4})")
TOTAL_RIDE_PATRON = re.compile(r"VALOR TOTAL:?\s*\$?\s*([\d,]+\.\d{2})")
AUTORIZACION_RIDE_PATRON = re.compile(r"(?<!\d)(\d{49}|\d{37}|\d{10})(?!\d)")


@dataclass
class LineaImportada:
    codigo_principal: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento: Decimal
    descuento_porcentaje: Decimal
    subtotal: Decimal
    codigo_tarifa: str | None
    tipo_impuesto: str | None
    # Campos aditivos (comprobantes recibidos): compras no los usa, tienen valor por defecto.
    codigo_auxiliar: str | None = None
    detalles_adicionales: tuple[tuple[str, str], ...] = ()
    codigo_impuesto: str | None = None
    codigo_porcentaje: str | None = None
    valor_impuesto: Decimal | None = None
    numero_linea: int | None = None


@dataclass
class DatosComprobante:
    formato: str  # "XML" o "RIDE"
    clave_acceso: str | None = None
    numero_documento: str | None = None
    fecha_emision: date | None = None
    emisor_ruc: str | None = None
    emisor_razon_social: str | None = None
    comprador_identificacion: str | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    xml_content: str | None = None
    # Campo aditivo (comprobantes recibidos): dirEstablecimiento de infoFactura.
    direccion_establecimiento: str | None = None
    # Claves: subtotal_15, iva_15, subtotal_5, iva_5, subtotal_0, subtotal_objeto, subtotal_exento, descuento, total
    totales: dict[str, Decimal] = field(default_factory=dict)
    lineas: list[LineaImportada] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)


def redondear_dos(valor: Decimal) -> Decimal:
    """Redondeo a 2 decimales, mitad hacia arriba (precios y cantidades de la importación)."""
    return valor.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def redondear_seis(valor: Decimal) -> Decimal:
    """Redondeo a 6 decimales, mitad hacia arriba (cantidades y precios unitarios de la importación)."""
    return valor.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)


def tipo_archivo(nombre: str | None, data: bytes) -> str:
    """Valida tamaño, extensión y firma del archivo. Devuelve "XML" o "RIDE"."""
    if len(data) > LIMITE_ARCHIVO_BYTES:
        raise ArchivoExcedeLimite()
    if not data:
        raise ArchivoNoSoportado()
    extension = PurePath(nombre or "").suffix.lower()
    if extension == ".pdf" and data.startswith(b"%PDF-"):
        return "RIDE"
    if extension == ".xml" and data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<"):
        return "XML"
    raise ArchivoNoSoportado()


def _verificar_seguro(data: bytes) -> None:
    """Rechaza DTD y entidades antes de parsear (evita entidades externas y expansión exponencial)."""
    mayusculas = data.upper()
    if b"<!DOCTYPE" in mayusculas or b"<!ENTITY" in mayusculas:
        raise XmlInseguro()


def _parsear(data: bytes) -> ET.Element:
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise XmlInvalido() from exc


def _nombre(elemento: ET.Element) -> str:
    return elemento.tag.rsplit("}", 1)[-1]


def _hijo(elemento: ET.Element, nombre: str) -> ET.Element | None:
    for hijo in elemento:
        if _nombre(hijo) == nombre:
            return hijo
    return None


def _hijos(elemento: ET.Element, nombre: str) -> list[ET.Element]:
    return [hijo for hijo in elemento if _nombre(hijo) == nombre]


def _txt(elemento: ET.Element | None, nombre: str) -> str | None:
    if elemento is None:
        return None
    hijo = _hijo(elemento, nombre)
    if hijo is None or hijo.text is None:
        return None
    return hijo.text.strip() or None


def _dec(valor: str | None, obligatorio: bool = False) -> Decimal:
    if valor is None:
        if obligatorio:
            raise XmlInvalido()
        return CERO
    try:
        return Decimal(valor)
    except InvalidOperation as exc:
        raise XmlInvalido() from exc


def _fecha_ddmmyyyy(valor: str | None) -> date | None:
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%d/%m/%Y").date()
    except ValueError:
        return None


def _fecha_autorizacion(valor: str | None) -> datetime | None:
    if not valor:
        return None
    try:
        fecha = datetime.fromisoformat(valor)
    except ValueError:
        try:
            fecha = datetime.strptime(valor, "%d/%m/%Y %H:%M:%S")
        except ValueError:
            return None
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=ZONA_ECUADOR)
    return fecha


def _numero(estab: str | None, pto: str | None, secuencial: str | None) -> str | None:
    if not (estab and pto and secuencial):
        return None
    if not (estab.isdigit() and pto.isdigit() and secuencial.isdigit()):
        return None
    return f"{int(estab):03d}-{int(pto):03d}-{int(secuencial):09d}"


def leer_xml(data: bytes) -> DatosComprobante:
    """XML de factura SRI v1.x, plano o dentro de <autorizacion><comprobante><![CDATA[...]]>."""
    _verificar_seguro(data)
    try:
        texto_original = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise XmlInvalido() from exc

    raiz = _parsear(data)
    numero_autorizacion = None
    fecha_autorizacion = None
    if _nombre(raiz) == "autorizacion":
        comprobante = (_txt(raiz, "comprobante") or "").strip()
        if not comprobante:
            raise XmlInvalido()
        interno = comprobante.encode("utf-8")
        _verificar_seguro(interno)
        raiz_factura = _parsear(interno)
        numero_autorizacion = _txt(raiz, "numeroAutorizacion")
        fecha_autorizacion = _fecha_autorizacion(_txt(raiz, "fechaAutorizacion"))
    else:
        raiz_factura = raiz

    if _nombre(raiz_factura) != "factura":
        raise XmlInvalido()
    info = _hijo(raiz_factura, "infoTributaria")
    info_factura = _hijo(raiz_factura, "infoFactura")
    if info is None or info_factura is None:
        raise XmlInvalido()

    datos = DatosComprobante(
        formato="XML",
        clave_acceso=_txt(info, "claveAcceso"),
        numero_documento=_numero(_txt(info, "estab"), _txt(info, "ptoEmi"), _txt(info, "secuencial")),
        fecha_emision=_fecha_ddmmyyyy(_txt(info_factura, "fechaEmision")),
        emisor_ruc=_txt(info, "ruc"),
        emisor_razon_social=_txt(info, "razonSocial"),
        comprador_identificacion=_txt(info_factura, "identificacionComprador"),
        numero_autorizacion=numero_autorizacion,
        fecha_autorizacion_sri=fecha_autorizacion,
        xml_content=texto_original,
        direccion_establecimiento=_txt(info_factura, "dirEstablecimiento"),
    )
    datos.totales = _totales_xml(info_factura, datos.advertencias)
    datos.lineas = _lineas_xml(raiz_factura, datos.advertencias)
    if numero_autorizacion is None and datos.clave_acceso:
        datos.advertencias.append("XML SIN AUTORIZACIÓN SRI: NO SE CARGA NÚMERO NI FECHA DE AUTORIZACIÓN")
    return datos


def _totales_xml(info_factura: ET.Element, advertencias: list[str]) -> dict[str, Decimal]:
    totales = {
        "subtotal_15": CERO,
        "iva_15": CERO,
        "subtotal_5": CERO,
        "iva_5": CERO,
        "subtotal_0": CERO,
        "subtotal_objeto": CERO,
        "subtotal_exento": CERO,
        "descuento": _dec(_txt(info_factura, "totalDescuento")),
        "total": _dec(_txt(info_factura, "importeTotal")),
    }
    contenedor = _hijo(info_factura, "totalConImpuestos")
    if contenedor is not None:
        for impuesto in _hijos(contenedor, "totalImpuesto"):
            if _txt(impuesto, "codigo") != CODIGO_IVA:
                advertencias.append(f"IMPUESTO CÓDIGO {_txt(impuesto, 'codigo')} NO SE IMPORTA: REVISAR EN EL XML")
                continue
            porcentaje = _txt(impuesto, "codigoPorcentaje")
            base = _dec(_txt(impuesto, "baseImponible"))
            valor = _dec(_txt(impuesto, "valor"))
            if porcentaje == "0":
                totales["subtotal_0"] += base
            elif porcentaje == "4":
                totales["subtotal_15"] += base
                totales["iva_15"] += valor
            elif porcentaje == "5":
                totales["subtotal_5"] += base
                totales["iva_5"] += valor
            elif porcentaje == "6":
                totales["subtotal_objeto"] += base
            elif porcentaje == "7":
                totales["subtotal_exento"] += base
            else:
                advertencias.append(f"TARIFA DE IVA NO SOPORTADA (CÓDIGO {porcentaje}): NO SE IMPORTA SU BASE")
    return totales


def _lineas_xml(raiz_factura: ET.Element, advertencias: list[str]) -> list[LineaImportada]:
    lineas: list[LineaImportada] = []
    contenedor = _hijo(raiz_factura, "detalles")
    if contenedor is None:
        return lineas
    for indice, detalle in enumerate(_hijos(contenedor, "detalle"), start=1):
        cantidad = _dec(_txt(detalle, "cantidad"), obligatorio=True)
        precio = _dec(_txt(detalle, "precioUnitario"), obligatorio=True)
        descuento = _dec(_txt(detalle, "descuento"))
        subtotal = _dec(_txt(detalle, "precioTotalSinImpuesto"))
        bruto = cantidad * precio
        porcentaje = (descuento * 100 / bruto).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if bruto > 0 else CERO

        impuestos = _hijo(detalle, "impuestos")
        codigo_tarifa = None
        valor_impuesto = None
        if impuestos is not None:
            iva = next((i for i in _hijos(impuestos, "impuesto") if _txt(i, "codigo") == CODIGO_IVA), None)
            codigo_tarifa = _txt(iva, "codigoPorcentaje")
            valor_texto = _txt(iva, "valor")
            valor_impuesto = _dec(valor_texto) if valor_texto is not None else None
        tipo = TIPOS_IVA.get(codigo_tarifa or "")
        if tipo is None:
            advertencias.append(f"LÍNEA {indice}: TARIFA DE IVA NO SOPORTADA, ELIJA EL IMPUESTO")

        descripcion = _txt(detalle, "descripcion") or _txt(detalle, "codigoPrincipal") or "SIN DESCRIPCIÓN"
        lineas.append(
            LineaImportada(
                codigo_principal=_txt(detalle, "codigoPrincipal"),
                descripcion=descripcion,
                cantidad=cantidad,
                precio_unitario=precio,
                descuento=descuento,
                descuento_porcentaje=porcentaje,
                subtotal=subtotal,
                codigo_tarifa=codigo_tarifa,
                tipo_impuesto=tipo,
                codigo_auxiliar=_txt(detalle, "codigoAuxiliar"),
                detalles_adicionales=_detalles_adicionales(detalle),
                codigo_impuesto=CODIGO_IVA if _tiene_iva(impuestos) else None,
                codigo_porcentaje=codigo_tarifa,
                valor_impuesto=valor_impuesto,
                numero_linea=indice,
            )
        )
    return lineas


def _tiene_iva(impuestos: ET.Element | None) -> bool:
    """True si el detalle trae un <impuesto> de código IVA (2)."""
    if impuestos is None:
        return False
    return any(_txt(i, "codigo") == CODIGO_IVA for i in _hijos(impuestos, "impuesto"))


def _detalles_adicionales(detalle: ET.Element) -> tuple[tuple[str, str], ...]:
    """detallesAdicionales/detAdicional: pares (nombre, valor) tomados de los atributos del XML."""
    bloque = _hijo(detalle, "detallesAdicionales")
    if bloque is None:
        return ()
    return tuple(
        ((item.get("nombre") or "").strip(), (item.get("valor") or "").strip())
        for item in _hijos(bloque, "detAdicional")
    )


def leer_ride(data: bytes) -> DatosComprobante:
    """RIDE PDF: solo texto (pypdf). Las líneas no se leen de forma fiable: la lista va vacía con advertencia."""
    try:
        lector = _abrir_pdf(data)
        texto = "\n".join((pagina.extract_text() or "") for pagina in lector.pages[:5])
    except RideIlegible:
        raise
    except Exception as exc:  # pypdf lanza distintos errores según el archivo
        raise RideIlegible() from exc

    datos = DatosComprobante(formato="RIDE")
    clave = CLAVE_PATRON.search(texto)
    if clave:
        datos.clave_acceso = clave.group(0)
    else:
        datos.advertencias.append("RIDE: NO SE ENCONTRÓ LA CLAVE DE ACCESO EN EL TEXTO DEL PDF")

    numero = NUMERO_PATRON.search(texto)
    if numero:
        datos.numero_documento = "-".join(numero.groups())
    elif datos.clave_acceso:
        c = datos.clave_acceso
        datos.numero_documento = f"{c[24:27]}-{c[27:30]}-{c[30:39]}"

    ruc = RUC_RIDE_PATRON.search(texto)
    if ruc:
        datos.emisor_ruc = ruc.group(1)
    elif datos.clave_acceso:
        datos.emisor_ruc = datos.clave_acceso[10:23]

    fecha = FECHA_RIDE_PATRON.search(texto)
    if fecha:
        datos.fecha_emision = _fecha_ddmmyyyy(fecha.group(1))
    elif datos.clave_acceso:
        c = datos.clave_acceso
        datos.fecha_emision = _fecha_ddmmyyyy(f"{c[0:2]}/{c[2:4]}/{c[4:8]}")

    total = TOTAL_RIDE_PATRON.search(texto)
    if total:
        datos.totales = {"total": _dec(total.group(1).replace(",", ""))}

    datos.numero_autorizacion = _autorizacion_ride(texto)
    if datos.numero_autorizacion is None:
        datos.advertencias.append("RIDE: NÚMERO DE AUTORIZACIÓN NO DETECTADO EN EL TEXTO")

    datos.advertencias.append("RIDE: LÍNEAS NO LEÍDAS, CARGUE EL XML O CAPTURE LAS LÍNEAS")
    datos.advertencias.append("RIDE: PROVEEDOR Y RAZÓN SOCIAL NO VERIFICADOS, REVISE LOS DATOS")
    return datos


def _autorizacion_ride(texto: str) -> str | None:
    """Número de autorización solo si aparece en una línea con la etiqueta AUTORIZACIÓN; si no, None."""
    for linea in texto.splitlines():
        if "AUTORIZACI" in linea.upper():
            encontrado = AUTORIZACION_RIDE_PATRON.search(linea)
            if encontrado:
                return encontrado.group(1)
    return None


def _abrir_pdf(data: bytes):
    """Abre el PDF con pypdf; rechaza PDFs cifrados (sin contraseña no hay texto que leer)."""
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(data))
    if lector.is_encrypted:
        raise RideIlegible()
    return lector
