"""Exportación de clientes (xlsx/pdf): mismos filtros y alcance que el listado, columnas elegibles y aislamiento por tenant."""

import io
import json
import uuid

import openpyxl
import pytest

import app.modules.clientes.application.use_cases.listar_clientes as casos

pytestmark = pytest.mark.integracion


def _etiqueta() -> str:
    return "CLI" + uuid.uuid4().hex[:8].upper()


def _ident(longitud: int = 10) -> str:
    return str(uuid.uuid4().int % 10**longitud).zfill(longitud)


def _crear(cliente, nombres: str) -> str:
    identificacion = _ident()
    r = cliente.post(
        "/clientes/",
        json={
            "identificacion": identificacion,
            "nombres": nombres,
            "correos": [f"{identificacion}@prueba.com"],
            "tipo_cliente": "PERSONA_NATURAL",
        },
    )
    assert r.status_code == 201, r.text
    return identificacion


def _filtro_etiqueta(tag: str) -> dict:
    return {"filters": json.dumps([{"field": "nombres", "op": "contains", "value": tag}])}


def _textos(contenido: bytes) -> list[str]:
    hoja = openpyxl.load_workbook(io.BytesIO(contenido)).active
    return [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]


def test_exportar_xlsx_con_encabezados_y_filas_filtradas(cliente):
    tag = _etiqueta()
    ident_a = _crear(cliente, f"{tag} UNO")
    _crear(cliente, f"{tag}-OTRO-SIN-COINCIDIR")
    r = cliente.get("/clientes/exportar", params={"format": "xlsx", "search": tag})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('clientes.xlsx"')
    textos = _textos(r.content)
    assert "IDENTIFICACIÓN" in textos and "RAZÓN SOCIAL" in textos and "CORREO" in textos
    assert ident_a in textos and f"{tag} UNO" in textos
    assert f"{tag}-OTRO-SIN-COINCIDIR" in textos


def test_exportar_respeta_filtro_avanzado(cliente):
    tag = _etiqueta()
    ident_a = _crear(cliente, f"{tag} FILTRADO")
    _crear(cliente, f"{tag} EXCLUIDO")
    r = cliente.get("/clientes/exportar", params={"format": "xlsx", **_filtro_etiqueta(f"{tag} FILTRADO")})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert ident_a in textos
    assert f"{tag} EXCLUIDO" not in textos


def test_exportar_pdf(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} PDF")
    r = cliente.get("/clientes/exportar", params={"format": "pdf", "search": tag})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].endswith('clientes.pdf"')
    assert r.content.startswith(b"%PDF")


def test_exportar_columnas_elegidas_y_formato_invalido(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COLUMNAS")
    r = cliente.get("/clientes/exportar", params={"format": "xlsx", "search": tag, "columns": "identificacion,nombres"})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert "IDENTIFICACIÓN" in textos and "NOMBRES" in textos
    assert "CORREO" not in textos and "RAZÓN SOCIAL" not in textos
    assert cliente.get("/clientes/exportar", params={"format": "csv"}).status_code == 422


def test_exportar_columna_desconocida_responde_400(cliente):
    r = cliente.get("/clientes/exportar", params={"format": "xlsx", "columns": "identificacion,inventada"})
    assert r.status_code == 400, r.text


def test_exportar_aislado_por_tenant(cliente, tenants):
    tag = _etiqueta()
    ident = _crear(cliente, f"{tag} SOLO DE A")
    r = cliente.con(tenants.b).get("/clientes/exportar", params={"format": "xlsx", "search": tag})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert ident not in textos and f"{tag} SOLO DE A" not in textos


def test_exportar_sin_token_responde_401(cliente):
    assert cliente.sin_token().get("/clientes/exportar", params={"format": "pdf"}).status_code == 401


def test_exportar_supera_el_tope_de_filas(cliente, monkeypatch):
    monkeypatch.setattr(casos, "LIMITE_FILAS_EXPORTACION", 1)
    tag = _etiqueta()
    _crear(cliente, f"{tag} TOPE 1")
    _crear(cliente, f"{tag} TOPE 2")
    r = cliente.get("/clientes/exportar", params={"format": "pdf", "search": tag})
    assert r.status_code == 400 and "Demasiadas filas" in r.json()["detail"]
