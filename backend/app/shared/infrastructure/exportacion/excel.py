"""Excel de listado (openpyxl). Lo llama solo `listado.generar_listado`, con filas ya normalizadas."""

from __future__ import annotations

import io
import re
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.drawing.image import Image as ImagenExcel
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.exportacion.texto import formato_fecha_hora, neutralizar_formula

COLOR_PRIMARIO = "29A0F5"  # hsl(205 91% 56%)
COLOR_TOTALES = "E6F4FE"
RELLENO_ENCABEZADO = PatternFill(start_color=COLOR_PRIMARIO, end_color=COLOR_PRIMARIO, fill_type="solid")
RELLENO_TOTALES = PatternFill(start_color=COLOR_TOTALES, end_color=COLOR_TOTALES, fill_type="solid")
FORMATO_NUMERO = "#,##0.00"
ANCHO_MINIMO = 10
ANCHO_MAXIMO = 60
ALTO_LOGO_PX = 60
FILAS_LOGO = 4
_CONTROL_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _escribir(hoja: Worksheet, fila: int, columna: int, valor: object):
    """Único punto de escritura de celdas: texto sin fórmulas ni caracteres de control."""
    celda = hoja.cell(row=fila, column=columna)
    if isinstance(valor, str):
        valor = _CONTROL_XML.sub("", valor)
    celda.value = neutralizar_formula(valor)
    if isinstance(celda.value, str):
        celda.data_type = "s"
    return celda


def _es_numero(valor: object) -> bool:
    return isinstance(valor, (Decimal, int, float)) and not isinstance(valor, bool)


def _lineas_encabezado(encabezado: EncabezadoListado) -> list[tuple[str, bool, int]]:
    """(texto, negrita, tamaño) de cada línea del encabezado, en MAYÚSCULAS."""
    usuario = f"USUARIO: {encabezado.usuario}" if encabezado.usuario else ""
    generado = f"GENERADO: {formato_fecha_hora(encabezado.generado_en)}"
    lineas = [
        (encabezado.empresa.upper(), True, 12),
        (f"RUC: {encabezado.ruc}" if encabezado.ruc else "RUC: -", False, 11),
        (encabezado.titulo.upper(), True, 14),
    ]
    if encabezado.filtros:
        lineas.append((f"FILTROS: {encabezado.filtros.upper()}", False, 11))
    lineas.append((" · ".join(parte for parte in (usuario, generado) if parte), False, 11))
    return lineas


def _ancho(columna: ColumnaExportacion, filas: list[dict]) -> float:
    if columna.ancho is not None:
        return columna.ancho
    mayor = len(columna.titulo)
    for fila in filas:
        mayor = max(mayor, len(str(fila.get(columna.clave, ""))))
    return min(max(mayor + 2, ANCHO_MINIMO), ANCHO_MAXIMO)


def construir_xlsx(
    encabezado: EncabezadoListado,
    columnas: list[ColumnaExportacion],
    filas: list[dict],
    totales: dict | None,
) -> bytes:
    """Filas y totales ya normalizados (ver listado.generar_listado)."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "LISTADO"

    inicio = 1
    if encabezado.logo:
        imagen = ImagenExcel(io.BytesIO(encabezado.logo))
        proporcion = imagen.width / imagen.height if imagen.height else 1
        imagen.height = ALTO_LOGO_PX
        imagen.width = int(ALTO_LOGO_PX * proporcion)
        hoja.add_image(imagen, "A1")
        inicio = FILAS_LOGO + 1

    lineas = _lineas_encabezado(encabezado)
    for desplazamiento, (texto, negrita, tamano) in enumerate(lineas):
        _escribir(hoja, inicio + desplazamiento, 1, texto).font = Font(bold=negrita, size=tamano)

    fila_tabla = inicio + len(lineas) + 1
    for indice, columna in enumerate(columnas, start=1):
        celda = _escribir(hoja, fila_tabla, indice, columna.titulo.upper())
        celda.fill = RELLENO_ENCABEZADO
        celda.font = Font(bold=True, color="FFFFFF")
        celda.alignment = Alignment(vertical="center", wrap_text=True)

    for desplazamiento, fila in enumerate(filas, start=1):
        for indice, columna in enumerate(columnas, start=1):
            valor = fila.get(columna.clave, "")
            celda = _escribir(hoja, fila_tabla + desplazamiento, indice, valor)
            if columna.numerica and _es_numero(valor):
                celda.number_format = FORMATO_NUMERO

    if totales is not None:
        fila_totales = fila_tabla + len(filas) + 1
        indice_etiqueta = next((i for i, c in enumerate(columnas) if c.clave not in totales), 0)
        for indice, columna in enumerate(columnas):
            if indice == indice_etiqueta:
                celda = _escribir(hoja, fila_totales, indice + 1, "TOTALES")
            elif columna.clave in totales:
                valor = totales[columna.clave]
                celda = _escribir(hoja, fila_totales, indice + 1, valor)
                if columna.numerica and _es_numero(valor):
                    celda.number_format = FORMATO_NUMERO
            else:
                continue
            celda.font = Font(bold=True)
            celda.fill = RELLENO_TOTALES

    ultima_fila = max(fila_tabla + len(filas), fila_tabla)
    hoja.auto_filter.ref = f"A{fila_tabla}:{get_column_letter(max(len(columnas), 1))}{ultima_fila}"
    hoja.freeze_panes = hoja.cell(row=fila_tabla + 1, column=1)
    for indice, columna in enumerate(columnas, start=1):
        hoja.column_dimensions[get_column_letter(indice)].width = _ancho(columna, filas)

    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()
