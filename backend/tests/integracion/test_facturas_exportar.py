"""Exportación de facturas (xlsx/pdf): mismos filtros y alcance que el listado, columnas elegibles y aislamiento por tenant."""

import io
import json
import random
from decimal import Decimal

import openpyxl
import pytest

pytestmark = pytest.mark.integracion


def _base() -> str:
    """Prefijo de número único por prueba: el filtro por numero aísla los datos propios."""
    return f"{random.randint(100000, 999999)}"


def _insertar(db, t, prefijo: str, indice: int, *, estado: str = "BORRADOR", total: str = "0") -> str:
    numero = f"001-001-{prefijo}{indice:03d}"
    db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, numero, tipo_receptor, estado, "
        "fecha_emision, subtotal_15, iva_15, total, creado_en) "
        "VALUES (:e, :p, :u, :num, 'consumidor_final', :est, CURRENT_DATE, :s, :iv, :t, now()) RETURNING id",
        {
            "e": t.empresa_id, "p": t.punto_emision_id, "u": t.usuario_id, "num": numero,
            "est": estado, "s": Decimal(total), "iv": Decimal("0"), "t": Decimal(total),
        },
    )
    return numero


def _filtro_numero(prefijo: str) -> dict:
    return {"filters": json.dumps([{"field": "numero", "op": "contains", "value": f"001-001-{prefijo}"}])}


def _textos(contenido: bytes) -> list[str]:
    hoja = openpyxl.load_workbook(io.BytesIO(contenido)).active
    return [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]


def test_exportar_xlsx_con_encabezados_y_filas_filtradas(cliente, db, tenants):
    prefijo = _base()
    numero_a = _insertar(db, tenants.a, prefijo, 1, estado="BORRADOR", total="11.50")
    _insertar(db, tenants.a, prefijo, 2, estado="CANCELADA", total="23.00")
    r = cliente.get("/facturas/exportar", params={"format": "xlsx", **_filtro_numero(prefijo)})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('facturas.xlsx"')
    textos = _textos(r.content)
    assert "NÚMERO" in textos and "CLIENTE" in textos and "TOTAL" in textos and "CLAVE DE ACCESO" in textos
    assert numero_a in textos
    assert f"001-001-{prefijo}002" in textos  # sin estado: el listado incluye ambas
    r = cliente.get("/facturas/exportar", params={"format": "xlsx", "estado": "BORRADOR", **_filtro_numero(prefijo)})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert numero_a in textos and f"001-001-{prefijo}002" not in textos


def test_exportar_pdf(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, total="5.00")
    r = cliente.get("/facturas/exportar", params={"format": "pdf", **_filtro_numero(prefijo)})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].endswith('facturas.pdf"')
    assert r.content.startswith(b"%PDF")


def test_exportar_columnas_elegidas_y_formato_invalido(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, total="7.00")
    r = cliente.get(
        "/facturas/exportar",
        params={"format": "xlsx", "columns": "numero,total", **_filtro_numero(prefijo)},
    )
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert "NÚMERO" in textos and "TOTAL" in textos
    assert "CLIENTE" not in textos and "CLAVE DE ACCESO" not in textos
    assert cliente.get("/facturas/exportar", params={"format": "csv"}).status_code == 422
    assert cliente.get("/facturas/exportar", params={"format": "xlsx", "columns": "numero,inventada"}).status_code == 400


def test_exportar_aislado_por_tenant(cliente, db, tenants):
    prefijo = _base()
    numero = _insertar(db, tenants.a, prefijo, 1, total="9.00")
    r = cliente.con(tenants.b).get("/facturas/exportar", params={"format": "xlsx", **_filtro_numero(prefijo)})
    assert r.status_code == 200, r.text
    assert numero not in _textos(r.content)


def test_exportar_sin_token_responde_401(cliente):
    assert cliente.sin_token().get("/facturas/exportar", params={"format": "pdf"}).status_code == 401
