"""Exportación de servicios (xlsx/pdf): mismos filtros y alcance que el listado, columnas elegibles y aislamiento por tenant."""

import io
import json
import uuid

import openpyxl
import pytest

pytestmark = pytest.mark.integracion


def _etiqueta() -> str:
    return "SRV" + uuid.uuid4().hex[:8].upper()


def _crear(cliente, nombre: str, precio: str, categoria: str = "consultoria") -> None:
    r = cliente.post(
        "/servicios/",
        json={"nombre": nombre, "precio_venta": precio, "tipo_impuesto": "15", "categoria": categoria},
    )
    assert r.status_code == 201, r.text


def _textos(contenido: bytes) -> list[str]:
    hoja = openpyxl.load_workbook(io.BytesIO(contenido)).active
    return [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]


def test_exportar_xlsx_con_encabezados_y_filas_filtradas(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} CONSULTA", "10.00", "consultoria")
    _crear(cliente, f"{tag} SOPORTE", "20.00", "soporte")
    r = cliente.get("/servicios/exportar", params={"format": "xlsx", "search": tag, "categoria": "soporte"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('servicios.xlsx"')
    textos = _textos(r.content)
    assert "CÓDIGO" in textos and "PRECIO DE VENTA" in textos and "TIPO DE IMPUESTO" in textos
    assert f"{tag} SOPORTE" in textos
    assert f"{tag} CONSULTA" not in textos


def test_exportar_pdf(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} PDF", "5.00")
    r = cliente.get("/servicios/exportar", params={"format": "pdf", "search": tag})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].endswith('servicios.pdf"')
    assert r.content.startswith(b"%PDF")


def test_exportar_columnas_elegidas_y_formato_invalido(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COLUMNAS", "7.50")
    r = cliente.get("/servicios/exportar", params={"format": "xlsx", "search": tag, "columns": "nombre,precio_venta"})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert "NOMBRE" in textos and "PRECIO DE VENTA" in textos
    assert "CÓDIGO" not in textos and "CATEGORÍA" not in textos
    assert cliente.get("/servicios/exportar", params={"format": "csv"}).status_code == 422
    assert cliente.get("/servicios/exportar", params={"format": "xlsx", "columns": "nombre,inventada"}).status_code == 400


def test_exportar_filtro_avanzado(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} CAPACITA", "30.00", "capacitacion")
    _crear(cliente, f"{tag} MANTIENE", "40.00", "mantenimiento")
    filtro = {"filters": json.dumps([{"field": "nombre", "op": "contains", "value": f"{tag} CAPACITA"}])}
    r = cliente.get("/servicios/exportar", params={"format": "xlsx", **filtro})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert f"{tag} CAPACITA" in textos and f"{tag} MANTIENE" not in textos


def test_exportar_aislado_por_tenant(cliente, tenants):
    tag = _etiqueta()
    _crear(cliente, f"{tag} SOLO DE A", "9.00")
    r = cliente.con(tenants.b).get("/servicios/exportar", params={"format": "xlsx", "search": tag})
    assert r.status_code == 200, r.text
    assert f"{tag} SOLO DE A" not in _textos(r.content)


def test_exportar_sin_token_responde_401(cliente):
    assert cliente.sin_token().get("/servicios/exportar", params={"format": "pdf"}).status_code == 401
