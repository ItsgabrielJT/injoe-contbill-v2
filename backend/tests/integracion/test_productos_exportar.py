"""Exportación de productos de inventario (xlsx/pdf): mismos filtros y alcance que el listado, columnas elegibles y aislamiento por tenant."""

import io
import json
import uuid

import openpyxl
import pytest

pytestmark = pytest.mark.integracion


def _etiqueta() -> str:
    return "INV" + uuid.uuid4().hex[:8].upper()


def _codigo() -> str:
    return "P" + uuid.uuid4().hex[:12].upper()


def _categoria(cliente) -> int:
    r = cliente.post("/categorias-producto/", json={"nombre": f"CAT {_etiqueta()}"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _bodega(cliente, tag: str) -> int:
    r = cliente.post("/bodegas/", json={"nombre": f"{tag} BODEGA"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _producto(cliente, categoria_id: int, bodega_id: int, nombre: str, precio: str) -> str:
    codigo = _codigo()
    r = cliente.post(
        "/productos/",
        json={
            "codigo": codigo,
            "nombre": nombre,
            "categoria_id": categoria_id,
            "precio_venta": precio,
            "tipo_impuesto": "15",
            "stock_inicial": {"bodega_id": bodega_id, "cantidad": "3"},
        },
    )
    assert r.status_code == 201, r.text
    return codigo


def _textos(contenido: bytes) -> list[str]:
    hoja = openpyxl.load_workbook(io.BytesIO(contenido)).active
    return [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]


def test_exportar_xlsx_con_encabezados_y_filas_filtradas(cliente):
    tag = _etiqueta()
    cat, bod = _categoria(cliente), _bodega(cliente, tag)
    codigo_a = _producto(cliente, cat, bod, f"{tag} ARTICULO A", "12.50")
    _producto(cliente, cat, bod, f"{tag} ARTICULO B", "8.00")
    filtro = {"filters": json.dumps([{"field": "nombre", "op": "contains", "value": f"{tag} ARTICULO A"}])}
    r = cliente.get("/productos/exportar", params={"format": "xlsx", **filtro})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('productos.xlsx"')
    textos = _textos(r.content)
    assert "CÓDIGO" in textos and "STOCK TOTAL" in textos and "PRECIO DE VENTA" in textos
    assert codigo_a in textos and f"{tag} ARTICULO A" in textos
    assert f"{tag} ARTICULO B" not in textos


def test_exportar_pdf(cliente):
    tag = _etiqueta()
    cat, bod = _categoria(cliente), _bodega(cliente, tag)
    _producto(cliente, cat, bod, f"{tag} PDF", "4.00")
    r = cliente.get("/productos/exportar", params={"format": "pdf", "search": tag})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].endswith('productos.pdf"')
    assert r.content.startswith(b"%PDF")


def test_exportar_columnas_elegidas_y_formato_invalido(cliente):
    tag = _etiqueta()
    cat, bod = _categoria(cliente), _bodega(cliente, tag)
    _producto(cliente, cat, bod, f"{tag} COLUMNAS", "2.00")
    r = cliente.get("/productos/exportar", params={"format": "xlsx", "search": tag, "columns": "nombre,stock_total"})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert "NOMBRE" in textos and "STOCK TOTAL" in textos
    assert "CÓDIGO" not in textos and "CATEGORÍA" not in textos
    assert cliente.get("/productos/exportar", params={"format": "csv"}).status_code == 422
    assert cliente.get("/productos/exportar", params={"format": "xlsx", "columns": "nombre,inventada"}).status_code == 400


def test_exportar_aislado_por_tenant(cliente, tenants):
    tag = _etiqueta()
    cat, bod = _categoria(cliente), _bodega(cliente, tag)
    codigo = _producto(cliente, cat, bod, f"{tag} SOLO DE A", "3.00")
    r = cliente.con(tenants.b).get("/productos/exportar", params={"format": "xlsx", "search": tag})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert codigo not in textos and f"{tag} SOLO DE A" not in textos


def test_exportar_sin_token_responde_401(cliente):
    assert cliente.sin_token().get("/productos/exportar", params={"format": "pdf"}).status_code == 401
