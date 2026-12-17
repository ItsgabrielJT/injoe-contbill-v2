"""Plantilla común de PDF de documentos (factura, compra, nota de venta, retención, notas de crédito, comprobantes).

Replica el diseño de la factura del sistema (facturacion/infrastructure/pdf_email.py::generar_pdf_factura):
encabezado con logo y datos de la empresa, recuadro de tipo/número/autorización (con código de barras),
bloque de tercero, tablas con columnas configurables, bloque de pago y totales, información adicional,
paginado "PÁGINA X DE Y", marca ANULADO con motivo/usuario/fecha y leyenda opcional.
Todo texto que escribe el usuario se imprime en MAYÚSCULAS.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from reportlab.graphics.barcode import code128
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.shared.infrastructure.exportacion.texto import formato_fecha_hora

MARGEN = 10 * mm
RESERVA_FILAS = 78 * mm
RESERVA_PIE = 18 * mm
ALTO_CAJA = 82 * mm
ALTO_CLIENTE = 26 * mm
ANCHO_PAGO = 72 * mm
GRIS_CABECERA = 0.94
LEYENDA_INTERNO = "DOCUMENTO INTERNO - NO VÁLIDO ANTE EL SRI"
LONGITUD_VALOR_CORTO = 28  # caracteres: por encima, la etiqueta va en línea aparte y el valor se envuelve


@dataclass(frozen=True)
class Emisor:
    nombre: str
    ruc: str
    direccion_matriz: str = ""
    direccion_sucursal: str = ""
    obligado_contabilidad: str | None = None  # p. ej. "SI"; None no imprime la línea
    logo: bytes | None = None


@dataclass(frozen=True)
class Caja:
    """Recuadro derecho: tipo de documento, número, campos adicionales y código de barras opcional."""

    titulo: str
    numero: str
    campos: list[tuple[str, str]] = field(default_factory=list)
    clave_acceso: str | None = None


@dataclass(frozen=True)
class Tercero:
    nombre: str
    identificacion: str
    fecha: str = ""  # ya formateada dd/mm/yyyy
    etiqueta_nombre: str = "RAZÓN SOCIAL / NOMBRES Y APELLIDOS:"
    direccion: str = ""
    telefono: str = ""
    correo: str = ""


@dataclass(frozen=True)
class Columna:
    clave: str
    titulo: str
    ancho_mm: float
    alineacion: str = "izquierda"  # izquierda | derecha | centro


@dataclass(frozen=True)
class Tabla:
    columnas: list[Columna]
    filas: list[dict[str, str]]
    titulo: str | None = None


@dataclass(frozen=True)
class Total:
    etiqueta: str
    valor: str
    destacado: bool = False


@dataclass(frozen=True)
class Anulacion:
    motivo: str
    usuario: str | None = None
    fecha: datetime | None = None


@dataclass(frozen=True)
class Documento:
    emisor: Emisor
    caja: Caja
    tercero: Tercero
    tablas: list[Tabla] = field(default_factory=list)
    totales: list[Total] = field(default_factory=list)
    pago_titulo: str = "FORMA DE PAGO"
    pago_lineas: list[tuple[str, str]] = field(default_factory=list)
    informacion_adicional: list[tuple[str, str]] = field(default_factory=list)
    anulacion: Anulacion | None = None
    leyenda: str | None = None  # p. ej. LEYENDA_INTERNO en retenciones de compra
    pie: str | None = None


class _LienzoDocumento(canvas.Canvas):
    """Al cerrar, dibuja pie, paginado, ANULADO y leyenda en cada página (ya se conoce el total de páginas)."""

    def __init__(self, buffer, pie_pagina: Callable[[canvas.Canvas, int, int], None]) -> None:
        super().__init__(buffer, pagesize=A4)
        self._pie_pagina = pie_pagina
        self._estados: list[dict] = []

    def showPage(self):
        if self._code:  # una página sin contenido no se guarda
            self._estados.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        if self._code:  # cierra la última página antes de numerar
            self.showPage()
        total = len(self._estados)
        for numero, estado in enumerate(self._estados, start=1):
            self.__dict__.update(estado)
            self._pie_pagina(self, numero, total)
            canvas.Canvas.showPage(self)  # base: escribe la página sin pasar por el guardado
        canvas.Canvas.save(self)


def _mayus(valor: object) -> str:
    return "" if valor is None else str(valor).upper()


def _recortar(texto: str, ancho: float, fuente: str, tamano: float) -> str:
    if stringWidth(texto, fuente, tamano) <= ancho:
        return texto
    corte = texto
    while corte and stringWidth(corte + "…", fuente, tamano) > ancho:
        corte = corte[:-1]
    return corte + "…"


def _lineas(texto: str, ancho: float, fuente: str, tamano: float) -> list[str]:
    return simpleSplit(texto or "", fuente, tamano, ancho) or [""]


def _codigo_barras(clave: str, ancho_max: float, alto: float):
    probe = code128.Code128(clave, barHeight=alto, barWidth=0.35, humanReadable=0, quiet=0)
    if probe.width <= 0:
        return None
    escala = ancho_max / probe.width
    return code128.Code128(clave, barHeight=alto, barWidth=0.35 * escala, humanReadable=0, quiet=0)


def _marca_anulado(lienzo: canvas.Canvas, anulacion: Anulacion, ancho: float, alto: float) -> None:
    partes = ["ANULADO", f"MOTIVO: {anulacion.motivo}"]
    if anulacion.usuario:
        partes.append(f"USUARIO: {anulacion.usuario}")
    if anulacion.fecha is not None:
        partes.append(f"FECHA: {formato_fecha_hora(anulacion.fecha)}")
    lienzo.setFillColorRGB(0.7, 0.1, 0.1)
    lienzo.setFont("Helvetica-Bold", 7)
    lienzo.drawString(MARGEN, alto - 6 * mm, _mayus(" · ".join(partes)))
    lienzo.saveState()
    lienzo.setFillColorRGB(0.8, 0.1, 0.1)
    lienzo.setFillAlpha(0.12)
    lienzo.setFont("Helvetica-Bold", 110)
    lienzo.translate(ancho / 2, alto / 2)
    lienzo.rotate(45)
    lienzo.drawCentredString(0, 0, "ANULADO")
    lienzo.restoreState()


def _pie_de_pagina(lienzo: canvas.Canvas, numero: int, total: int, documento: Documento) -> None:
    ancho, alto = A4
    if documento.anulacion is not None:
        _marca_anulado(lienzo, documento.anulacion, ancho, alto)
    lienzo.setFont("Helvetica", 6)
    lienzo.setFillColorRGB(0.4, 0.4, 0.4)
    lienzo.drawString(MARGEN, 6 * mm, _mayus(documento.pie))
    lienzo.drawRightString(ancho - MARGEN, 6 * mm, f"PÁGINA {numero} DE {total}")
    if documento.leyenda:
        lienzo.setFont("Helvetica-Bold", 7)
        lienzo.setFillColorRGB(0.7, 0.1, 0.1)
        lienzo.drawCentredString(ancho / 2, 12 * mm, documento.leyenda)
    lienzo.setFillColorRGB(0, 0, 0)


def _dibujar_encabezado(pdf: canvas.Canvas, documento: Documento, contenido: float, y_top: float) -> None:
    ancho_caja = contenido * 0.49
    x_izq = MARGEN
    x_der = MARGEN + ancho_caja + contenido * 0.02
    pdf.rect(x_izq, y_top - ALTO_CAJA, ancho_caja, ALTO_CAJA)
    pdf.rect(x_der, y_top - ALTO_CAJA, ancho_caja, ALTO_CAJA)

    emisor = documento.emisor
    if emisor.logo:
        try:
            pdf.drawImage(ImageReader(io.BytesIO(emisor.logo)), x_izq + 3 * mm, y_top - 24 * mm,
                          width=42 * mm, height=20 * mm, preserveAspectRatio=True, mask="auto")
        except Exception:
            pass  # un logo que no se puede dibujar no impide generar el documento
    y = y_top - 28 * mm
    pdf.setFont("Helvetica-Bold", 9)
    for linea in _lineas(_mayus(emisor.nombre), ancho_caja - 8 * mm, "Helvetica-Bold", 9):
        pdf.drawString(x_izq + 3 * mm, y, linea)
        y -= 4 * mm
    pdf.setFont("Helvetica", 7)
    datos_emisor = [
        ("DIRECCIÓN MATRIZ:", emisor.direccion_matriz),
        ("DIRECCIÓN SUCURSAL:", emisor.direccion_sucursal),
        ("OBLIGADO A LLEVAR CONTABILIDAD:", emisor.obligado_contabilidad),
    ]
    for etiqueta, valor in datos_emisor:
        if not valor:
            continue
        for linea in _lineas(f"{etiqueta} {_mayus(valor)}", ancho_caja - 8 * mm, "Helvetica", 7):
            pdf.drawString(x_izq + 3 * mm, y, linea)
            y -= 3.6 * mm

    caja = documento.caja
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawCentredString(x_der + ancho_caja / 2, y_top - 7 * mm, _mayus(caja.titulo))
    cursor = y_top - 13 * mm
    ancho_valor = ancho_caja - 8 * mm

    def fila(etiqueta: str, valor: str) -> None:
        nonlocal cursor
        valor_mayus = _mayus(valor) or "-"
        pdf.setFont("Helvetica-Bold", 7)
        if len(valor_mayus) > LONGITUD_VALOR_CORTO:
            pdf.drawString(x_der + 3 * mm, cursor, etiqueta)
            cursor -= 3.4 * mm
            pdf.setFont("Helvetica", 7)
            for linea in _lineas(valor_mayus, ancho_valor, "Helvetica", 7):
                pdf.drawString(x_der + 3 * mm, cursor, linea)
                cursor -= 3.4 * mm
            return
        pdf.drawString(x_der + 3 * mm, cursor, etiqueta)
        pdf.setFont("Helvetica", 7)
        pdf.drawString(x_der + 38 * mm, cursor, valor_mayus)
        cursor -= 4 * mm

    fila("R.U.C.:", emisor.ruc)
    fila("NO.:", caja.numero)
    for etiqueta, valor in caja.campos:
        fila(_mayus(etiqueta), valor)

    barra_w = ancho_caja - 8 * mm
    barra_h = 13 * mm
    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(x_der + ancho_caja / 2, cursor - 1 * mm, "CLAVE DE ACCESO")
    if caja.clave_acceso:
        codigo = _codigo_barras(caja.clave_acceso, barra_w, barra_h)
        if codigo:
            codigo.drawOn(pdf, x_der + 4 * mm + (barra_w - codigo.width) / 2, y_top - ALTO_CAJA + 7 * mm)
    pdf.setFont("Courier", 5.5)
    pdf.drawCentredString(x_der + ancho_caja / 2, y_top - ALTO_CAJA + 3.5 * mm, caja.clave_acceso or "-")


def _dibujar_tercero(pdf: canvas.Canvas, tercero: Tercero, y: float, contenido: float) -> float:
    pdf.rect(MARGEN, y - ALTO_CLIENTE, contenido, ALTO_CLIENTE)

    def campo(x_mm: float, y_mm: float, etiqueta: str, valor: str, valor_en_mm: float, ancho_mm: float | None = None):
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(MARGEN + x_mm * mm, y - y_mm * mm, etiqueta)
        texto = _mayus(valor) or "-"
        if ancho_mm is not None:
            texto = _recortar(texto, ancho_mm * mm, "Helvetica", 7)
        pdf.setFont("Helvetica", 7)
        pdf.drawString(MARGEN + valor_en_mm * mm, y - y_mm * mm, texto)

    campo(3, 5, tercero.etiqueta_nombre, tercero.nombre, 62)
    campo(3, 10, "IDENTIFICACIÓN:", tercero.identificacion, 28)
    campo(110, 10, "FECHA:", tercero.fecha, 122)
    campo(3, 20, "DIRECCIÓN:", tercero.direccion, 22, ancho_mm=100)
    campo(3, 25, "TELÉFONO:", tercero.telefono, 23)
    campo(80, 25, "EMAIL:", tercero.correo, 92)
    return y - ALTO_CLIENTE


def _cabecera_tabla(pdf: canvas.Canvas, columnas: list[Columna], anchos: list[float], y: float) -> None:
    pdf.setFillColorRGB(GRIS_CABECERA, GRIS_CABECERA, GRIS_CABECERA)
    pdf.rect(MARGEN, y - 6 * mm, sum(anchos), 6 * mm, fill=1, stroke=1)
    pdf.setFillColorRGB(0, 0, 0)
    pdf.setFont("Helvetica-Bold", 6)
    x = MARGEN
    for columna, ancho in zip(columnas, anchos, strict=True):
        pdf.drawCentredString(x + ancho / 2, y - 4 * mm, _mayus(columna.titulo))
        x += ancho


def _anchos(columnas: list[Columna], contenido: float) -> list[float]:
    """Anchos en puntos. Si no llenan el ancho útil se escalan para llenarlo; nunca se recorta una columna."""
    pesos = [columna.ancho_mm * mm for columna in columnas]
    factor = contenido / sum(pesos)
    return [peso * factor for peso in pesos]


def _dibujar_tabla(pdf: canvas.Canvas, tabla: Tabla, y: float, contenido: float, alto_pagina: float) -> float:
    anchos = _anchos(tabla.columnas, contenido)
    if tabla.titulo:
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(MARGEN, y, _mayus(tabla.titulo))
        y -= 4 * mm
    _cabecera_tabla(pdf, tabla.columnas, anchos, y)
    y -= 10 * mm
    pdf.setFont("Helvetica", 6)
    for fila in tabla.filas:
        if y < RESERVA_FILAS:
            pdf.showPage()
            y = alto_pagina - 20 * mm
            _cabecera_tabla(pdf, tabla.columnas, anchos, y)
            y -= 10 * mm
            pdf.setFont("Helvetica", 6)
        x = MARGEN
        for columna, ancho in zip(tabla.columnas, anchos, strict=True):
            valor = _recortar(_mayus(fila.get(columna.clave)), ancho - 2 * mm, "Helvetica", 6)
            if columna.alineacion == "derecha":
                pdf.drawRightString(x + ancho - 1 * mm, y, valor)
            elif columna.alineacion == "centro":
                pdf.drawCentredString(x + ancho / 2, y, valor)
            else:
                pdf.drawString(x + 1 * mm, y, valor)
            x += ancho
        y -= 4.2 * mm
    pdf.line(MARGEN, y + 2 * mm, MARGEN + contenido, y + 2 * mm)
    return y


def _dibujar_pago_y_totales(pdf: canvas.Canvas, documento: Documento, y: float, contenido: float,
                            alto_pagina: float) -> float:
    alto = max(68 * mm, 14 * mm + 3.3 * mm * len(documento.totales))
    if y - alto < RESERVA_PIE:
        pdf.showPage()
        y = alto_pagina - 20 * mm
    ancho_totales = contenido - ANCHO_PAGO - 4 * mm
    x_totales = MARGEN + ANCHO_PAGO + 4 * mm
    pdf.rect(MARGEN, y - alto, ANCHO_PAGO, alto)
    pdf.rect(x_totales, y - alto, ancho_totales, alto)

    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(MARGEN + 3 * mm, y - 6 * mm, _mayus(documento.pago_titulo))
    cursor = y - 12 * mm
    for izquierda, derecha in documento.pago_lineas:
        pdf.setFont("Helvetica", 7)
        pdf.drawString(MARGEN + 3 * mm, cursor, _recortar(_mayus(izquierda), ANCHO_PAGO - 30 * mm, "Helvetica", 7))
        pdf.drawRightString(MARGEN + ANCHO_PAGO - 3 * mm, cursor, _mayus(derecha))
        cursor -= 4 * mm

    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(x_totales + 3 * mm, y - 6 * mm, "RESUMEN DE TOTALES")
    ty = y - 11 * mm
    for total in documento.totales:
        pdf.setFont("Helvetica-Bold" if total.destacado else "Helvetica", 7)
        pdf.drawString(x_totales + 3 * mm, ty, _mayus(total.etiqueta))
        pdf.drawRightString(MARGEN + contenido - 4 * mm, ty, _mayus(total.valor))
        ty -= 3.3 * mm
    return y - alto


def _dibujar_informacion_adicional(pdf: canvas.Canvas, documento: Documento, y: float, contenido: float,
                                   alto_pagina: float) -> None:
    if not documento.informacion_adicional:
        return
    alto = 10 * mm + 4.2 * mm * len(documento.informacion_adicional)
    if y - 6 * mm - alto < RESERVA_PIE:
        pdf.showPage()
        y = alto_pagina - 16 * mm
    else:
        y -= 6 * mm
    pdf.rect(MARGEN, y - alto, contenido, alto)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(MARGEN + 3 * mm, y - 5 * mm, "INFORMACIÓN ADICIONAL")
    ly = y - 10 * mm
    for etiqueta, valor in documento.informacion_adicional:
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(MARGEN + 3 * mm, ly, f"{_mayus(etiqueta)}:")
        pdf.setFont("Helvetica", 7)
        pdf.drawString(MARGEN + 40 * mm, ly, _recortar(_mayus(valor), contenido - 46 * mm, "Helvetica", 7))
        ly -= 4.2 * mm


def generar_pdf_documento(documento: Documento) -> bytes:
    """PDF del documento con la plantilla común. Único punto de salida para documentos del sistema."""
    buffer = io.BytesIO()
    ancho_pagina, alto_pagina = A4
    contenido = ancho_pagina - 2 * MARGEN
    pdf = _LienzoDocumento(buffer, lambda lienzo, n, total: _pie_de_pagina(lienzo, n, total, documento))

    y_top = alto_pagina - MARGEN
    _dibujar_encabezado(pdf, documento, contenido, y_top)
    y = _dibujar_tercero(pdf, documento.tercero, y_top - ALTO_CAJA - 4 * mm, contenido) - 4 * mm
    for tabla in documento.tablas:
        y = _dibujar_tabla(pdf, tabla, y, contenido, alto_pagina) - 6 * mm
    if documento.totales or documento.pago_lineas:
        y = _dibujar_pago_y_totales(pdf, documento, y, contenido, alto_pagina)
    _dibujar_informacion_adicional(pdf, documento, y, contenido, alto_pagina)

    pdf.save()
    return buffer.getvalue()
