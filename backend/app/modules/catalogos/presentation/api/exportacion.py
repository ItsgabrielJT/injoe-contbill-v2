"""Exportación de catálogos (xlsx/pdf) con el generador común de listados: mismo encabezado, colores y totales."""

from __future__ import annotations

from typing import Literal

from app.modules.catalogos.application.dto import DatosExportacion, ListarCatalogoQuery
from app.modules.catalogos.domain.entities import Catalogo, RegistroCatalogo
from app.shared.infrastructure.exportacion.listado import generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.pdf.logo import logo_o_predeterminado

FormatoExportacion = Literal["xlsx", "pdf"]
MEDIA_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}

TITULOS: dict[Catalogo, str] = {
    Catalogo.TIPOS_CREDITO: "TIPOS DE CRÉDITO",
    Catalogo.GRUPOS_PROVEEDOR: "GRUPOS DE PROVEEDOR",
    Catalogo.BANCOS: "BANCOS",
    Catalogo.CUENTAS_BANCARIAS: "CUENTAS BANCARIAS",
    Catalogo.TIPOS_RETENCION: "TIPOS DE RETENCIÓN",
    Catalogo.FORMAS_PAGO: "FORMAS DE PAGO",
}

_AUDITORIA = [
    ColumnaExportacion("creado_en", "CREADO EN", ancho=14),
    ColumnaExportacion("creado_por_nombre", "CREADO POR", ancho=22),
    ColumnaExportacion("actualizado_en", "ACTUALIZADO EN", ancho=14),
    ColumnaExportacion("actualizado_por_nombre", "ACTUALIZADO POR", ancho=22),
    ColumnaExportacion("eliminado_en", "ELIMINADO EN", ancho=14),
    ColumnaExportacion("eliminado_por_nombre", "ELIMINADO POR", ancho=22),
]

_PROPIAS: dict[Catalogo, list[ColumnaExportacion]] = {
    Catalogo.TIPOS_CREDITO: [
        ColumnaExportacion("nombre", "NOMBRE", ancho=28),
        ColumnaExportacion("cuotas", "CUOTAS", ancho=9),
        ColumnaExportacion("periodicidad", "PERIODICIDAD", ancho=14),
        ColumnaExportacion("orden", "ORDEN", ancho=8),
        ColumnaExportacion("aplica_venta", "APLICA VENTA", ancho=12),
        ColumnaExportacion("aplica_compra", "APLICA COMPRA", ancho=12),
    ],
    Catalogo.GRUPOS_PROVEEDOR: [
        ColumnaExportacion("codigo", "CÓDIGO", ancho=12),
        ColumnaExportacion("nombre", "NOMBRE", ancho=28),
        ColumnaExportacion("descripcion", "DESCRIPCIÓN", ancho=36),
    ],
    Catalogo.BANCOS: [ColumnaExportacion("nombre", "NOMBRE", ancho=36)],
    Catalogo.CUENTAS_BANCARIAS: [
        ColumnaExportacion("banco_nombre", "BANCO", ancho=28),
        ColumnaExportacion("numero_cuenta", "NÚMERO DE CUENTA", ancho=20),
        ColumnaExportacion("tipo", "TIPO", ancho=12),
        ColumnaExportacion("saldo", "SALDO", ancho=14, numerica=True, moneda=True),
    ],
    Catalogo.TIPOS_RETENCION: [
        ColumnaExportacion("tipo", "TIPO", ancho=10),
        ColumnaExportacion("codigo_sri", "CÓDIGO SRI", ancho=12),
        ColumnaExportacion("porcentaje", "PORCENTAJE", ancho=12, numerica=True),
        ColumnaExportacion("nombre", "NOMBRE", ancho=40),
    ],
    Catalogo.FORMAS_PAGO: [
        ColumnaExportacion("codigo", "CÓDIGO", ancho=12),
        ColumnaExportacion("nombre", "NOMBRE", ancho=28),
        ColumnaExportacion("forma_pago_sri_nombre", "FORMA DE PAGO SRI", ancho=30),
        ColumnaExportacion("aplica_venta", "VENTA", ancho=10),
        ColumnaExportacion("aplica_compra", "COMPRA", ancho=10),
    ],
}


def columnas(catalogo: Catalogo) -> list[ColumnaExportacion]:
    return [*_PROPIAS[catalogo], ColumnaExportacion("activo", "ACTIVO", ancho=9), *_AUDITORIA]


def _fila(registro: RegistroCatalogo) -> dict:
    auditoria = registro.auditoria
    return {
        **registro.valores,
        "activo": registro.activo,
        "creado_en": auditoria.creado_en,
        "creado_por_nombre": auditoria.creado_por_nombre,
        "actualizado_en": auditoria.actualizado_en,
        "actualizado_por_nombre": auditoria.actualizado_por_nombre,
        "eliminado_en": auditoria.eliminado_en,
        "eliminado_por_nombre": auditoria.eliminado_por_nombre,
    }


def _texto_filtros(query: ListarCatalogoQuery) -> str:
    partes: list[str] = []
    if query.search:
        partes.append(f"BÚSQUEDA: {query.search}")
    if query.activo is not None:
        partes.append(f"ACTIVO: {'SÍ' if query.activo else 'NO'}")
    for condicion in query.condiciones:
        partes.append(f"{condicion.campo} {condicion.op} {condicion.valor}")
    return " · ".join(partes).upper() if partes else "SIN FILTROS"


def generar_exportacion(
    catalogo: Catalogo,
    formato: FormatoExportacion,
    datos: DatosExportacion,
    query: ListarCatalogoQuery,
) -> bytes:
    encabezado = EncabezadoListado(
        titulo=TITULOS[catalogo],
        empresa=(datos.empresa or "").upper(),
        ruc=datos.ruc,
        usuario=(datos.usuario or "").upper() or None,
        filtros=_texto_filtros(query),
        logo=logo_o_predeterminado(datos.logo),
    )
    filas = [_fila(registro) for registro in datos.registros]
    totales = None
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        totales = {"saldo": sum((registro.valores["saldo"] for registro in datos.registros), start=0)}
    return generar_listado(formato, encabezado, columnas(catalogo), filas, totales)
