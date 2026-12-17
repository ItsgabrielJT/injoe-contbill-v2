"""Filtro avanzado, orden, totales sobre todo lo filtrado (más de una página) y compatibilidad del listado de facturas."""

import json
import random
from decimal import Decimal

import pytest

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _base() -> str:
    """Prefijo de número único por prueba: el filtro por numero aísla los datos propios."""
    return f"{random.randint(100000, 999999)}"


def _insertar(db, t, prefijo: str, indice: int, *, estado: str = "BORRADOR", subtotal_15: str = "0", iva_15: str = "0", total: str = "0") -> int:
    numero = f"001-001-{prefijo}{indice:03d}"
    return db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, numero, tipo_receptor, estado, "
        "fecha_emision, subtotal_15, iva_15, total, creado_en) "
        "VALUES (:e, :p, :u, :num, 'consumidor_final', :est, CURRENT_DATE, :s, :iv, :t, now()) RETURNING id",
        {
            "e": t.empresa_id, "p": t.punto_emision_id, "u": t.usuario_id, "num": numero,
            "est": estado, "s": Decimal(subtotal_15), "iv": Decimal(iva_15), "t": Decimal(total),
        },
    )


def test_filtro_valido_por_numero_y_estado(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, estado="BORRADOR", total="11.50")
    _insertar(db, tenants.a, prefijo, 2, estado="CANCELADA", total="23.00")
    filtro_numero = {"field": "numero", "op": "contains", "value": f"001-001-{prefijo}"}
    r = cliente.get("/facturas/", params=_filtros(filtro_numero))
    assert r.status_code == 200 and r.json()["total"] == 2
    r = cliente.get(
        "/facturas/",
        params=_filtros(filtro_numero, {"field": "estado", "op": "is", "value": "CANCELADA"}),
    )
    assert r.status_code == 200
    assert [x["numero"] for x in r.json()["data"]] == [f"001-001-{prefijo}002"]


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "total", "op": "contains", "value": "5"},
        {"field": "estado", "op": "is", "value": "ANULADA_RARO"},
        {"field": "tipo_receptor", "op": "is", "value": "EXTRANJERO"},
        {"field": "subtotal", "op": "drop", "value": 1},
    ],
)
def test_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/facturas/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_totales_suman_todo_lo_filtrado_con_mas_de_una_pagina(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, subtotal_15="10.00", iva_15="1.50", total="11.50")
    _insertar(db, tenants.a, prefijo, 2, subtotal_15="20.00", iva_15="3.00", total="23.00")
    _insertar(db, tenants.a, prefijo, 3, subtotal_15="30.00", iva_15="4.50", total="34.50")
    params = _filtros({"field": "numero", "op": "contains", "value": f"001-001-{prefijo}"})
    r = cliente.get("/facturas/", params={"size": 2, "page": 1, **params})
    cuerpo = r.json()
    assert cuerpo["total"] == 3 and cuerpo["pages"] == 2 and len(cuerpo["data"]) == 2
    totales = cuerpo["totales"]
    assert totales["cantidad"] == 3
    assert Decimal(totales["subtotal"]) == Decimal("60.00")
    assert Decimal(totales["iva_15"]) == Decimal("9.00")
    assert Decimal(totales["total"]) == Decimal("69.00")
    segunda = cliente.get("/facturas/", params={"size": 2, "page": 2, **params}).json()
    assert len(segunda["data"]) == 1 and segunda["totales"] == totales


def test_orden_por_total_descendente(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, total="5.00")
    _insertar(db, tenants.a, prefijo, 2, total="50.00")
    filtro = _filtros({"field": "numero", "op": "contains", "value": f"001-001-{prefijo}"})
    r = cliente.get("/facturas/", params={"sort": "-total", **filtro})
    assert [Decimal(x["total"]) for x in r.json()["data"]] == [Decimal("50.00"), Decimal("5.00")]
    invalido = cliente.get("/facturas/", params={"sort": "id; DROP TABLE facturas"})
    assert invalido.status_code == 200


def test_respuesta_antigua_sigue_compatible(cliente, db, tenants):
    prefijo = _base()
    _insertar(db, tenants.a, prefijo, 1, total="7.00")
    r = cliente.get("/facturas/", params={"search": f"001-001-{prefijo}", "page": 1, "size": 10})
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "totales"} <= set(cuerpo)
    assert {"cantidad", "subtotal", "iva_15", "iva_5", "iva_0", "total"} <= set(cuerpo["totales"])
    assert cuerpo["total"] == 1
