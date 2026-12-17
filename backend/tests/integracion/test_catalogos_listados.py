"""Orden (sort), filtro avanzado (filters) y exportación xlsx/pdf de los catálogos, contra la app con rollback."""

import io
import json
from datetime import date, timedelta

import openpyxl
import pytest

from app.modules.catalogos.application.use_cases import catalogos as casos

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _bancos(cliente, *nombres: str) -> dict[str, int]:
    ids = {}
    for nombre in nombres:
        r = cliente.post("/bancos/", json={"nombre": nombre})
        assert r.status_code == 201, r.text
        ids[nombre] = r.json()["data"]["id"]
    return ids


def _nombres(respuesta) -> list[str]:
    return [x["nombre"] for x in respuesta.json()["data"]]


def test_orden_por_campo_y_descendente_y_lista_blanca(cliente):
    _bancos(cliente, "BANCO ALFA", "BANCO BETA", "BANCO GAMMA")
    asc = cliente.get("/bancos/?size=50", params={"sort": "nombre"})
    assert _nombres(asc) == sorted(_nombres(asc))
    desc = cliente.get("/bancos/?size=50", params={"sort": "-nombre"})
    assert _nombres(desc) == sorted(_nombres(desc), reverse=True)
    # campo fuera de la lista blanca: cae al orden por defecto (nombre ascendente), sin error
    invalido = cliente.get("/bancos/?size=50", params={"sort": "id; DROP TABLE bancos"})
    assert invalido.status_code == 200 and _nombres(invalido) == sorted(_nombres(invalido))


def test_orden_por_auditoria_y_numerico(cliente):
    _bancos(cliente, "BANCO UNO", "BANCO DOS")
    r = cliente.get("/bancos/?size=50", params={"sort": "-creado_por_nombre"})
    assert r.status_code == 200 and r.json()["total"] >= 2
    cuentas = cliente.get("/cuentas-bancarias/?size=50", params={"sort": "-saldo"})
    assert cuentas.status_code == 200


def test_filtro_texto_contiene_y_negacion(cliente):
    _bancos(cliente, "BANCO ALFA", "BANCO BETA")
    r = cliente.get("/bancos/", params=_filtros({"field": "nombre", "op": "contains", "value": "beta"}))
    assert r.status_code == 200 and _nombres(r) == ["BANCO BETA"]
    r = cliente.get("/bancos/", params=_filtros({"field": "nombre", "op": "not_contains", "value": "ALFA"}))
    assert "BANCO ALFA" not in _nombres(r) and "BANCO BETA" in _nombres(r)


def test_filtro_enum_activo_si_no(cliente):
    ids = _bancos(cliente, "BANCO SI", "BANCO NO")
    cliente.patch(f"/bancos/{ids['BANCO NO']}/desactivar")
    solo_inactivos = cliente.get("/bancos/", params=_filtros({"field": "activo", "op": "is", "value": "NO"}))
    assert _nombres(solo_inactivos) == ["BANCO NO"]
    en_lista = cliente.get("/bancos/", params=_filtros({"field": "activo", "op": "in", "value": ["SI"]}))
    assert "BANCO NO" not in _nombres(en_lista) and "BANCO SI" in _nombres(en_lista)


def test_filtro_numero_y_banco_nombre_en_cuentas(cliente):
    ids = _bancos(cliente, "BANCO CUENTAS ALFA", "BANCO CUENTAS BETA")
    for nombre, saldo, numero in [("BANCO CUENTAS ALFA", "100", "A-1"), ("BANCO CUENTAS BETA", "500", "B-1")]:
        r = cliente.post("/cuentas-bancarias/", json={"banco_id": ids[nombre], "numero_cuenta": numero, "tipo": "AHORROS", "saldo": saldo})
        assert r.status_code == 201, r.text
    r = cliente.get("/cuentas-bancarias/", params=_filtros({"field": "saldo", "op": "gte", "value": 200}))
    numeros = [x["numero_cuenta"] for x in r.json()["data"]]
    assert "B-1" in numeros and "A-1" not in numeros
    r = cliente.get("/cuentas-bancarias/", params=_filtros({"field": "banco_nombre", "op": "starts_with", "value": "banco cuentas alfa"}))
    assert [x["numero_cuenta"] for x in r.json()["data"]] == ["A-1"]


def test_filtro_fecha_de_creacion_por_rango(cliente):
    _bancos(cliente, "BANCO FECHA")
    hoy = date.today()
    rango = [(hoy - timedelta(days=1)).isoformat(), (hoy + timedelta(days=1)).isoformat()]
    r = cliente.get("/bancos/", params=_filtros({"field": "creado_en", "op": "between", "value": rango}))
    assert r.status_code == 200 and "BANCO FECHA" in _nombres(r)
    r = cliente.get("/bancos/", params=_filtros({"field": "creado_en", "op": "before", "value": "2000-01-01"}))
    assert r.status_code == 200 and r.json()["total"] == 0


def test_auditoria_filtra_eliminados_por_nombre_de_usuario(cliente, tenants):
    ids = _bancos(cliente, "BANCO AUDITADO")
    cuenta = cliente.post("/cuentas-bancarias/", json={"banco_id": ids["BANCO AUDITADO"], "numero_cuenta": "X-9", "tipo": "CORRIENTE"})
    cid = cuenta.json()["data"]["id"]
    assert cliente.delete(f"/cuentas-bancarias/{cid}").status_code == 204
    r = cliente.get(
        "/cuentas-bancarias/auditoria",
        params=_filtros({"field": "eliminado_por_nombre", "op": "contains", "value": tenants.a.nombre_usuario.split()[0]}),
    )
    assert r.status_code == 200
    assert any(x["id"] == cid for x in r.json()["data"])
    vigentes = cliente.get(
        "/cuentas-bancarias/", params=_filtros({"field": "eliminado_por_nombre", "op": "not_empty"})
    )
    assert vigentes.status_code == 200 and vigentes.json()["total"] == 0


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "nombre", "op": "gt", "value": "x"},
        {"field": "cuotas", "op": "contains", "value": "3"},
        {"field": "nombre", "op": "contains", "value": "x", "extra": 1},
    ],
)
def test_filtro_invalido_responde_400(cliente, filtro):
    r = cliente.get("/tipos-credito/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_filtro_json_malformado_y_demasiadas_condiciones(cliente):
    assert cliente.get("/bancos/", params={"filters": "{no es json"}).status_code == 400
    assert cliente.get("/bancos/", params={"filters": json.dumps({"field": "nombre"})}).status_code == 400
    muchas = [{"field": "nombre", "op": "contains", "value": "a"}] * 21
    assert cliente.get("/bancos/", params=_filtros(*muchas)).status_code == 400


def test_filtros_en_auditoria_y_sustentos_sin_token(cliente):
    assert cliente.get("/bancos/auditoria", params=_filtros({"field": "campo_inventado", "op": "eq", "value": "x"})).status_code == 400
    assert cliente.sin_token().get("/bancos/exportar", params={"formato": "pdf"}).status_code == 401


def test_exportar_xlsx_con_encabezado_y_filtros(cliente, tenants):
    _bancos(cliente, "BANCO XLSX", "BANCO OTRO")
    r = cliente.get("/bancos/exportar", params={"formato": "xlsx", **_filtros({"field": "nombre", "op": "contains", "value": "xlsx"})})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('bancos.xlsx"')
    hoja = openpyxl.load_workbook(io.BytesIO(r.content)).active
    textos = [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "BANCOS" in textos
    assert "BANCO XLSX" in textos and "BANCO OTRO" not in textos
    assert any("NOMBRE CONTAINS XLSX" in t for t in textos)


def test_exportar_pdf_y_formato_invalido(cliente):
    _bancos(cliente, "BANCO PDF")
    r = cliente.get("/bancos/exportar", params={"formato": "pdf"})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf"
    assert cliente.get("/bancos/exportar", params={"formato": "csv"}).status_code == 422


def test_exportar_cuentas_con_total_de_saldo(cliente):
    ids = _bancos(cliente, "BANCO TOTAL")
    for numero, saldo in [("T-1", "10.50"), ("T-2", "4.50")]:
        cliente.post("/cuentas-bancarias/", json={"banco_id": ids["BANCO TOTAL"], "numero_cuenta": numero, "tipo": "AHORROS", "saldo": saldo})
    r = cliente.get("/cuentas-bancarias/exportar", params={"formato": "xlsx", "sort": "-saldo"})
    assert r.status_code == 200
    hoja = openpyxl.load_workbook(io.BytesIO(r.content)).active
    textos = [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "TOTALES" in [t.upper() for t in textos]


def test_exportar_respeta_tope_de_filas(cliente, monkeypatch):
    monkeypatch.setattr(casos, "MAX_FILAS_EXPORTACION", 2)
    _bancos(cliente, "BANCO TOPE 1", "BANCO TOPE 2", "BANCO TOPE 3")
    r = cliente.get("/bancos/exportar", params={"formato": "pdf"})
    assert r.status_code == 400 and "Demasiadas filas" in r.json()["detail"]
    r = cliente.get("/bancos/exportar", params=_filtros({"field": "nombre", "op": "eq", "value": "BANCO TOPE 1"}) | {"formato": "pdf"})
    assert r.status_code == 200


def test_exportar_aislado_por_tenant(cliente, tenants):
    _bancos(cliente, "BANCO SOLO DE A")
    r = cliente.con(tenants.b).get("/bancos/exportar", params={"formato": "xlsx"})
    assert r.status_code == 200
    hoja = openpyxl.load_workbook(io.BytesIO(r.content)).active
    textos = [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "BANCO SOLO DE A" not in textos
