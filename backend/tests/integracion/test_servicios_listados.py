"""Filtro avanzado, orden, totales sobre todo lo filtrado (más de una página) y compatibilidad del listado de servicios."""

import json
import uuid
from decimal import Decimal

import pytest

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _etiqueta() -> str:
    return "SRV" + uuid.uuid4().hex[:8].upper()


def _crear(cliente, nombre: str, precio: str, categoria: str = "consultoria") -> int:
    r = cliente.post(
        "/servicios/",
        json={"nombre": nombre, "precio_venta": precio, "tipo_impuesto": "15", "categoria": categoria},
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def test_filtro_valido_por_etiqueta_y_categoria(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} CONSULTA", "10.00", "consultoria")
    _crear(cliente, f"{tag} SOPORTE", "20.00", "soporte")
    r = cliente.get("/servicios/", params=_filtros({"field": "nombre", "op": "contains", "value": tag}))
    assert r.status_code == 200 and r.json()["total"] == 2
    r = cliente.get(
        "/servicios/",
        params=_filtros(
            {"field": "nombre", "op": "contains", "value": tag},
            {"field": "categoria", "op": "is", "value": "soporte"},
        ),
    )
    assert r.status_code == 200
    assert [x["nombre"] for x in r.json()["data"]] == [f"{tag} SOPORTE"]


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "nombre", "op": "gt", "value": "x"},
        {"field": "precio_venta", "op": "contains", "value": "5"},
        {"field": "categoria", "op": "is", "value": "INEXISTENTE"},
        {"field": "tipo_impuesto", "op": "is", "value": "99"},
    ],
)
def test_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/servicios/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_paginacion_con_filtro_sobre_mas_de_una_pagina(cliente):
    tag = _etiqueta()
    for indice, precio in enumerate(["10.25", "20.50", "30.75"]):
        _crear(cliente, f"{tag} ITEM {indice}", precio)
    filtro = _filtros({"field": "nombre", "op": "contains", "value": tag})
    cuerpo = cliente.get("/servicios/", params={"size": 2, "page": 1, **filtro}).json()
    assert cuerpo["total"] == 3 and cuerpo["pages"] == 2 and len(cuerpo["data"]) == 2
    segunda = cliente.get("/servicios/", params={"size": 2, "page": 2, **filtro}).json()
    assert segunda["total"] == 3 and len(segunda["data"]) == 1


def test_orden_por_precio_descendente(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} BAJO", "5.00")
    _crear(cliente, f"{tag} ALTO", "50.00")
    filtro = _filtros({"field": "nombre", "op": "contains", "value": tag})
    r = cliente.get("/servicios/", params={"size": 10, "sort": "-precio_venta", **filtro})
    assert [x["nombre"] for x in r.json()["data"]] == [f"{tag} ALTO", f"{tag} BAJO"]
    invalido = cliente.get("/servicios/", params={"sort": "id; DROP TABLE servicios"})
    assert invalido.status_code == 200


def test_respuesta_antigua_sigue_compatible(cliente):
    tag = _etiqueta()
    _crear(cliente, f"{tag} COMPAT", "7.00")
    r = cliente.get("/servicios/", params={"search": tag, "page": 1, "size": 10})
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "message"} <= set(cuerpo)
    assert cuerpo["total"] == 1
    assert {"id", "nombre", "precio_venta", "tipo_impuesto", "categoria", "activo"} <= set(cuerpo["data"][0])
