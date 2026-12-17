"""Exportación de proveedores (xlsx/pdf): mismos filtros y alcance que el listado, columnas elegibles y aislamiento por tenant."""

import io
import uuid

import openpyxl
import pytest

pytestmark = pytest.mark.integracion


def _etiqueta() -> str:
    return "PRV" + uuid.uuid4().hex[:8].upper()


def _ident(longitud: int = 10) -> str:
    return str(uuid.uuid4().int % 10**longitud).zfill(longitud)


def _crear(cliente, nombres: str) -> str:
    identificacion = _ident()
    r = cliente.post(
        "/proveedores/",
        json={
            "identificacion": identificacion,
            "nombres": nombres,
            "tipo_persona": "PERSONA_NATURAL",
            "correo": f"{identificacion}@prueba.com",
        },
    )
    assert r.status_code == 201, r.text
    return identificacion


def _textos(contenido: bytes) -> list[str]:
    hoja = openpyxl.load_workbook(io.BytesIO(contenido)).active
    return [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]


def test_exportar_xlsx_con_encabezados_y_filas_filtradas(cliente):
    tag = _etiqueta()
    ident_a = _crear(cliente, f"{tag} UNO")
    _crear(cliente, f"{tag} DOS")
    r = cliente.get("/proveedores/exportar", params={"format": "xlsx", "search": f"{tag} UNO"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('proveedores.xlsx"')
    textos = _textos(r.content)
    assert "IDENTIFICACIÓN" in textos and "TIPO DE PERSONA" in textos and "GRUPO" in textos
    assert ident_a in textos and f"{tag} UNO" in textos
    assert f"{tag} DOS" not in textos


def test_exportar_pdf(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} PDF")
    r = cliente.get("/proveedores/exportar", params={"format": "pdf", "search": tag})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].endswith('proveedores.pdf"')
    assert r.content.startswith(b"%PDF")


def test_exportar_columnas_elegidas_y_formato_invalido(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COLUMNAS")
    r = cliente.get("/proveedores/exportar", params={"format": "xlsx", "search": tag, "columns": "nombres,correo"})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert "NOMBRES" in textos and "CORREO" in textos
    assert "IDENTIFICACIÓN" not in textos and "GRUPO" not in textos
    assert cliente.get("/proveedores/exportar", params={"format": "csv"}).status_code == 422
    assert cliente.get("/proveedores/exportar", params={"format": "xlsx", "columns": "nombres,inventada"}).status_code == 400


def test_exportar_filtro_activo(cliente):
    tag = _etiqueta()
    ident = _crear(cliente, f"{tag} ACTIVO")
    r = cliente.get("/proveedores/exportar", params={"format": "xlsx", "search": tag, "activo": "false"})
    assert r.status_code == 200, r.text
    assert ident not in _textos(r.content)


def test_exportar_aislado_por_tenant(cliente, tenants):
    tag = _etiqueta()
    ident = _crear(cliente, f"{tag} SOLO DE A")
    r = cliente.con(tenants.b).get("/proveedores/exportar", params={"format": "xlsx", "search": tag})
    assert r.status_code == 200, r.text
    textos = _textos(r.content)
    assert ident not in textos and f"{tag} SOLO DE A" not in textos


def test_exportar_sin_token_responde_401(cliente):
    assert cliente.sin_token().get("/proveedores/exportar", params={"format": "pdf"}).status_code == 401
