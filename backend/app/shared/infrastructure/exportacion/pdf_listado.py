"""PDF de listado (reportlab). Lo llama solo `listado.generar_listado`, con filas ya normalizadas."""

from __future__ import annotations

import io
from decimal import Decimal
from xml.sax.saxutils import escape, unescape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.shared.domain.dinero import formatear
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.exportacion.texto import formato_fecha_hora

COLOR_PRIMARIO = colors.HexColor("#29A0F5")  # hsl(205 91% 56%)
COLOR_TOTALES = colors.HexColor("#E6F4FE")
COLOR_CEBRA = colors.HexColor("#F5FAFE")
COLOR_REJILLA = colors.HexColor("#D0D0D0")
FUENTE = "Helvetica"
FUENTE_NEGRITA = "Helvetica-Bold"
MARGEN = 15 * mm
COLUMNAS_PARA_A3 = 12
ANCHO_POR_DEFECTO_PT = 72.0
ALTO_LOGO_MM = 16
ANCHO_LOGO_MM = 40
TAMANO_CELDA = 8


class _LienzoNumerado(canvas.Canvas):
    """Escribe 'PÁGINA X DE Y' al cerrar el documento, cuando ya se conoce el total de páginas."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._estados: list[dict] = []

    def showPage(self):
        self._estados.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._estados)
        for estado in self._estados:
            self.__dict__.update(estado)
            self.setFont(FUENTE, 8)
            self.setFillColor(colors.grey)
            self.drawRightString(self._pagesize[0] - MARGEN, 8 * mm, f"PÁGINA {self._pageNumber} DE {total}")
            super().showPage()
        super().save()


def _anchos(
    columnas: list[ColumnaExportacion],
    disponible: float,
    filas: list[dict] | None = None,
    totales: dict | None = None,
) -> list[float]:
    """Reparte el ancho útil entre columnas: proporcional a `ancho_pdf` (o 72 pt) para llenar la hoja sin recortes.
    Cada columna recibe al menos el ancho de su palabra más larga (título, valores y totales) más padding.
    Si la suma de mínimos no cabe, se aplica un tope común T a los mínimos (el mayor T que cabe): solo se
    recortan las columnas con tokens más anchos que T; el resto conserva su mínimo."""
    if all(columna.ancho_pdf is None for columna in columnas):
        pesos = [disponible / len(columnas)] * len(columnas)
    else:
        pesos = [columna.ancho_pdf or ANCHO_POR_DEFECTO_PT for columna in columnas]
    minimos = _minimos(columnas, filas or [], totales)
    if sum(minimos) > disponible:
        minimos = _con_tope(minimos, disponible)
    sobrante = disponible - sum(minimos)
    factor = sobrante / sum(pesos)
    return [minimo + peso * factor for minimo, peso in zip(minimos, pesos)]


def _con_tope(minimos: list[float], disponible: float) -> list[float]:
    """Aplica min(minimo, T) con el mayor T tal que la suma resultante quepa en `disponible` (bisección)."""
    inferior, superior = 0.0, max(minimos)
    for _ in range(64):
        medio = (inferior + superior) / 2
        if sum(min(minimo, medio) for minimo in minimos) <= disponible:
            inferior = medio
        else:
            superior = medio
    return [min(minimo, inferior) for minimo in minimos]


def _minimos(columnas: list[ColumnaExportacion], filas: list[dict], totales: dict | None) -> list[float]:
    """Ancho mínimo por columna: palabra más larga en su fuente/tamaño + padding de celda (6 pt a cada lado) + 1 pt."""
    textos: list[list[tuple[str, str]]] = [[(columna.titulo.upper(), FUENTE_NEGRITA)] for columna in columnas]
    for fila in filas:
        for indice, columna in enumerate(columnas):
            textos[indice].append((_texto_plano(columna, fila.get(columna.clave)), FUENTE))
    if totales is not None:
        indice_etiqueta = _indice_etiqueta(columnas, totales)
        for indice, columna in enumerate(columnas):
            if indice == indice_etiqueta:
                textos[indice].append(("TOTALES", FUENTE_NEGRITA))
            elif columna.clave in totales:
                textos[indice].append((_texto_plano(columna, totales[columna.clave]), FUENTE_NEGRITA))
    padding = 2 * 6 + 1
    return [
        max(stringWidth(palabra, fuente, TAMANO_CELDA)
            for texto, fuente in celdas
            for palabra in (texto.split() or [""]))
        + padding
        for celdas in textos
    ]


def _texto_plano(columna: ColumnaExportacion, valor: object) -> str:
    return unescape(_texto_celda(columna, valor))


def _indice_etiqueta(columnas: list[ColumnaExportacion], totales: dict) -> int:
    return next((i for i, c in enumerate(columnas) if c.clave not in totales), 0)


def _texto_celda(columna: ColumnaExportacion, valor: object) -> str:
    if valor is None or valor == "":
        return ""
    if isinstance(valor, Decimal) and columna.numerica:
        return formatear(valor, simbolo="$" if columna.moneda else "")
    return escape(str(valor))


def _cabecera(encabezado: EncabezadoListado, disponible: float) -> list:
    estilo_empresa = ParagraphStyle("Empresa", parent=getSampleStyleSheet()["Normal"], fontName=FUENTE_NEGRITA,
                                    fontSize=13, textColor=COLOR_PRIMARIO, leading=16)
    estilo_titulo = ParagraphStyle("Titulo", parent=estilo_empresa, fontSize=15, leading=18, spaceBefore=2)
    estilo_meta = ParagraphStyle("Meta", parent=getSampleStyleSheet()["Normal"], fontName=FUENTE, fontSize=9,
                                 leading=12)
    textos = [Paragraph(escape(encabezado.empresa.upper()), estilo_empresa)]
    textos.append(Paragraph(escape(f"RUC: {encabezado.ruc}" if encabezado.ruc else "RUC: -"), estilo_meta))
    textos.append(Paragraph(escape(encabezado.titulo.upper()), estilo_titulo))
    if encabezado.filtros:
        textos.append(Paragraph(f"<b>FILTROS:</b> {escape(encabezado.filtros.upper())}", estilo_meta))
    usuario = f"USUARIO: {escape(encabezado.usuario.upper())} · " if encabezado.usuario else ""
    textos.append(Paragraph(f"{usuario}GENERADO: {formato_fecha_hora(encabezado.generado_en)}", estilo_meta))

    bloques: list = []
    if encabezado.logo:
        logo = Image(io.BytesIO(encabezado.logo), width=ANCHO_LOGO_MM * mm, height=ALTO_LOGO_MM * mm,
                     kind="proportional")
        tabla = Table([[logo, textos]], colWidths=[ANCHO_LOGO_MM * mm + 6 * mm, disponible - ANCHO_LOGO_MM * mm - 6 * mm])
        tabla.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        bloques.append(tabla)
    else:
        bloques.extend(textos)
    bloques.append(Spacer(1, 5 * mm))
    return bloques


def construir_pdf(
    encabezado: EncabezadoListado,
    columnas: list[ColumnaExportacion],
    filas: list[dict],
    totales: dict | None,
) -> bytes:
    """Filas y totales ya normalizados (ver listado.generar_listado)."""
    tamano = A3 if len(columnas) > COLUMNAS_PARA_A3 else A4
    tamano_pagina = landscape(tamano)
    disponible = tamano_pagina[0] - 2 * MARGEN

    estilo_normal = getSampleStyleSheet()["Normal"]
    estilo_encabezado = ParagraphStyle("EncabezadoCelda", parent=estilo_normal, fontName=FUENTE_NEGRITA,
                                       fontSize=TAMANO_CELDA, leading=TAMANO_CELDA + 2, alignment=TA_LEFT,
                                       textColor=colors.white)
    estilo_celda = ParagraphStyle("Celda", parent=estilo_normal, fontName=FUENTE, fontSize=TAMANO_CELDA,
                                  leading=TAMANO_CELDA + 2, alignment=TA_LEFT)
    estilo_numero = ParagraphStyle("CeldaNumero", parent=estilo_celda, alignment=TA_RIGHT)
    estilo_total = ParagraphStyle("Total", parent=estilo_celda, fontName=FUENTE_NEGRITA)
    estilo_total_numero = ParagraphStyle("TotalNumero", parent=estilo_total, alignment=TA_RIGHT)

    datos = [[Paragraph(escape(columna.titulo.upper()), estilo_encabezado) for columna in columnas]]
    for fila in filas:
        datos.append([
            Paragraph(_texto_celda(columna, fila.get(columna.clave)),
                      estilo_numero if columna.numerica else estilo_celda)
            for columna in columnas
        ])
    if totales is not None:
        indice_etiqueta = _indice_etiqueta(columnas, totales)
        linea = []
        for indice, columna in enumerate(columnas):
            if indice == indice_etiqueta:
                linea.append(Paragraph("TOTALES", estilo_total))
            elif columna.clave in totales:
                estilo = estilo_total_numero if columna.numerica else estilo_total
                linea.append(Paragraph(_texto_celda(columna, totales[columna.clave]), estilo))
            else:
                linea.append(Paragraph("", estilo_total))
        datos.append(linea)

    tabla = Table(datos, colWidths=_anchos(columnas, disponible, filas, totales), repeatRows=1)
    estilos = [
        ("BACKGROUND", (0, 0), (-1, 0), COLOR_PRIMARIO),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.25, COLOR_REJILLA),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for indice in range(1, len(filas) + 1):
        if indice % 2 == 0:
            estilos.append(("BACKGROUND", (0, indice), (-1, indice), COLOR_CEBRA))
    if totales is not None:
        estilos.append(("BACKGROUND", (0, len(datos) - 1), (-1, len(datos) - 1), COLOR_TOTALES))
    tabla.setStyle(TableStyle(estilos))

    historia = _cabecera(encabezado, disponible) + [tabla]
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=tamano_pagina,
        leftMargin=MARGEN,
        rightMargin=MARGEN,
        topMargin=MARGEN,
        bottomMargin=MARGEN,
        title=encabezado.titulo.upper(),
        author=encabezado.empresa.upper(),
    )
    documento.build(historia, canvasmaker=_LienzoNumerado)
    return buffer.getvalue()
