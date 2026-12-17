"""Filtro avanzado (filters), orden (sort) y compatibilidad del listado de proveedores, contra la app con rollback."""

import json
import uuid

import pytest

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _etiqueta() -> str:
    return "PRV" + uuid.uuid4().hex[:8].upper()


def _ident(longitud: int = 10) -> str:
    return str(uuid.uuid4().int % 10**longitud).zfill(longitud)


def _crear(cliente, nombres: str, tipo: str = "PERSONA_NATURAL", identificacion: str | None = None) -> int:
    r = cliente.post(
        "/proveedores/",
        json={
            "identificacion": identificacion or _ident(),
            "nombres": nombres,
            "tipo_persona": tipo,
            "correo": f"{nombres.replace(' ', '').lower()}@prueba.com",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def test_filtro_valido_por_etiqueta_y_tipo(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} NATURAL", "PERSONA_NATURAL")
    _crear(cliente, f"{tag} JURIDICO", "PERSONA_JURIDICA", _ident(13))
    r = cliente.get("/proveedores/", params=_filtros({"field": "nombres", "op": "contains", "value": tag}))
    assert r.status_code == 200 and r.json()["total"] == 2
    r = cliente.get(
        "/proveedores/",
        params=_filtros(
            {"field": "nombres", "op": "contains", "value": tag},
            {"field": "tipo_persona", "op": "is", "value": "PERSONA_JURIDICA"},
        ),
    )
    assert r.status_code == 200
    assert [x["nombres"] for x in r.json()["data"]] == [f"{tag} JURIDICO"]


def test_filtro_grupo_proveedor_id_valido(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} SIN GRUPO")
    r = cliente.get(
        "/proveedores/",
        params=_filtros(
            {"field": "nombres", "op": "contains", "value": tag},
            {"field": "grupo_proveedor_id", "op": "eq", "value": 999999},
        ),
    )
    assert r.status_code == 200 and r.json()["total"] == 0


def test_filtro_activo_enum_si_no(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} ACTIVO")
    r = cliente.get(
        "/proveedores/",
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
        {"field": "tipo_persona", "op": "contains", "value": "PERSONA"},
        {"field": "tipo_persona", "op": "is", "value": "EXTRANJERO"},
    ],
)
def test_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/proveedores/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_orden_por_campo_y_descendente(cliente):
    tag = _etiqueta()
    for sufijo in ("ALFA", "BETA", "GAMMA"):
        _crear(cliente, f"{tag} {sufijo}")
    filtro = _filtros({"field": "nombres", "op": "contains", "value": tag})
    asc = cliente.get("/proveedores/", params={"size": 100, "sort": "nombres", **filtro})
    nombres = [x["nombres"] for x in asc.json()["data"]]
    assert nombres == sorted(nombres) and len(nombres) == 3
    desc = cliente.get("/proveedores/", params={"size": 100, "sort": "-nombres", **filtro})
    assert [x["nombres"] for x in desc.json()["data"]] == sorted(nombres, reverse=True)
    invalido = cliente.get("/proveedores/", params={"sort": "id; DROP TABLE proveedores"})
    assert invalido.status_code == 200


def test_respuesta_antigua_sigue_compatible(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COMPAT")
    r = cliente.get("/proveedores/", params={"search": tag, "page": 1, "size": 10})
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "message"} <= set(cuerpo)
    assert cuerpo["total"] == 1
    assert {"id", "identificacion", "nombres", "tipo_persona", "activo"} <= set(cuerpo["data"][0])
