"""Filtro avanzado (filters), orden (sort) y compatibilidad del listado de clientes, contra la app con rollback."""

import json
import uuid

import pytest

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _etiqueta() -> str:
    return "CLI" + uuid.uuid4().hex[:8].upper()


def _crear(cliente, nombres: str, identificacion: str, tipo: str = "PERSONA_NATURAL") -> int:
    r = cliente.post(
        "/clientes/",
        json={
            "identificacion": identificacion,
            "nombres": nombres,
            "correos": [f"{identificacion}@prueba.com"],
            "tipo_cliente": tipo,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _ident(longitud: int = 10) -> str:
    return str(uuid.uuid4().int % 10**longitud).zfill(longitud)


def test_filtro_valido_por_etiqueta_y_tipo(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} NATURAL", _ident(), "PERSONA_NATURAL")
    _crear(cliente, f"{tag} JURIDICA", _ident(13), "PERSONA_JURIDICA")
    r = cliente.get("/clientes/", params=_filtros({"field": "nombres", "op": "contains", "value": tag}))
    assert r.status_code == 200
    assert r.json()["total"] == 2
    r = cliente.get(
        "/clientes/",
        params=_filtros(
            {"field": "nombres", "op": "contains", "value": tag},
            {"field": "tipo_cliente", "op": "is", "value": "PERSONA_JURIDICA"},
        ),
    )
    assert r.status_code == 200
    assert [x["nombres"] for x in r.json()["data"]] == [f"{tag} JURIDICA"]


def test_filtro_activo_enum_si_no(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} ACTIVO", _ident())
    r = cliente.get(
        "/clientes/",
        params=_filtros(
            {"field": "nombres", "op": "contains", "value": tag},
            {"field": "activo", "op": "is", "value": "NO"},
        ),
    )
    assert r.status_code == 200 and r.json()["total"] == 0


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "nombres", "op": "gt", "value": "x"},
        {"field": "tipo_cliente", "op": "contains", "value": "PERSONA"},
        {"field": "tipo_cliente", "op": "is", "value": "EXTRANJERO"},
        {"field": "nombres", "op": "contains", "value": "x", "extra": 1},
    ],
)
def test_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/clientes/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_orden_por_campo_y_descendente(cliente):
    tag = _etiqueta()
    for sufijo in ("ALFA", "BETA", "GAMMA"):
        _crear(cliente, f"{tag} {sufijo}", _ident())
    asc = cliente.get("/clientes/", params={"size": 100, "sort": "nombres", **_filtros({"field": "nombres", "op": "contains", "value": tag})})
    nombres = [x["nombres"] for x in asc.json()["data"]]
    assert nombres == sorted(nombres) and len(nombres) == 3
    desc = cliente.get("/clientes/", params={"size": 100, "sort": "-nombres", **_filtros({"field": "nombres", "op": "contains", "value": tag})})
    assert [x["nombres"] for x in desc.json()["data"]] == sorted(nombres, reverse=True)
    invalido = cliente.get("/clientes/", params={"sort": "id; DROP TABLE clientes"})
    assert invalido.status_code == 200


def test_respuesta_antigua_sigue_compatible(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COMPAT", _ident())
    r = cliente.get("/clientes/", params={"search": tag, "page": 1, "size": 10})
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "message"} <= set(cuerpo)
    assert cuerpo["total"] == 1
    assert {"id", "identificacion", "nombres", "tipo_cliente", "activo", "correos"} <= set(cuerpo["data"][0])
