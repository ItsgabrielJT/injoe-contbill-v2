"""Filtro avanzado, orden, totales sobre todo lo filtrado y compatibilidad de los listados de productos y movimientos."""

import json
import uuid
from decimal import Decimal

import pytest

from app.modules.inventario.public import etiqueta_comprobante

pytestmark = pytest.mark.integracion


def _filtros(*condiciones) -> dict:
    return {"filters": json.dumps(list(condiciones))}


def _etiqueta() -> str:
    return "INV" + uuid.uuid4().hex[:8].upper()


def _codigo() -> str:
    return "P" + uuid.uuid4().hex[:12].upper()


def _bodega(cliente, tag: str) -> int:
    r = cliente.post("/bodegas/", json={"nombre": f"{tag} BODEGA"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _categoria(cliente) -> int:
    r = cliente.post("/categorias-producto/", json={"nombre": f"CAT {_etiqueta()}"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _producto(cliente, categoria_id: int, bodega_id: int, nombre: str, precio: str, cantidad: str) -> int:
    r = cliente.post(
        "/productos/",
        json={
            "codigo": _codigo(),
            "nombre": nombre,
            "categoria_id": categoria_id,
            "precio_venta": precio,
            "tipo_impuesto": "15",
            "stock_inicial": {"bodega_id": bodega_id, "cantidad": cantidad},
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _todas_las_paginas(cliente, ruta: str, params: dict) -> list[dict]:
    pagina, datos = 1, []
    while True:
        r = cliente.get(ruta, params={**params, "page": pagina, "size": 1})
        assert r.status_code == 200, r.text
        cuerpo = r.json()
        datos.extend(cuerpo["data"])
        if pagina >= cuerpo["pages"]:
            return datos
        pagina += 1


# ---------- productos ----------


def test_productos_filtro_valido_y_numerico(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    cat = _categoria(cliente)
    _producto(cliente, cat, bodega, f"{tag} POCO", "5.00", "1")
    _producto(cliente, cat, bodega, f"{tag} MUCHO", "6.00", "9")
    r = cliente.get("/productos/", params=_filtros({"field": "nombre", "op": "contains", "value": tag}))
    assert r.status_code == 200 and r.json()["total"] == 2
    r = cliente.get(
        "/productos/",
        params=_filtros(
            {"field": "nombre", "op": "contains", "value": tag},
            {"field": "stock_total", "op": "gte", "value": 5},
        ),
    )
    assert r.status_code == 200
    assert [x["nombre"] for x in r.json()["data"]] == [f"{tag} MUCHO"]


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "precio_venta", "op": "contains", "value": "5"},
        {"field": "tipo_impuesto", "op": "is", "value": "99"},
        {"field": "stock_total", "op": "drop", "value": 1},
    ],
)
def test_productos_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/productos/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_productos_totales_suman_todo_lo_filtrado_con_mas_de_una_pagina(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    cat = _categoria(cliente)
    datos = [("A", "10.25", "1"), ("B", "20.50", "2"), ("C", "30.75", "3")]
    for sufijo, precio, cantidad in datos:
        _producto(cliente, cat, bodega, f"{tag} {sufijo}", precio, cantidad)
    params = _filtros({"field": "nombre", "op": "contains", "value": tag})
    r = cliente.get("/productos/", params={"size": 2, "page": 1, **params})
    cuerpo = r.json()
    assert cuerpo["total"] == 3 and cuerpo["pages"] == 2 and len(cuerpo["data"]) == 2
    assert Decimal(cuerpo["totales"]["stock_total"]) == Decimal("6")
    assert set(cuerpo["totales"]) == {"stock_total"}
    segunda = cliente.get("/productos/", params={"size": 2, "page": 2, **params}).json()
    assert len(segunda["data"]) == 1 and segunda["totales"] == cuerpo["totales"]


def test_productos_respuesta_antigua_sigue_compatible(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    _producto(cliente, _categoria(cliente), bodega, f"{tag} COMPAT", "3.00", "4")
    r = cliente.get("/productos/", params={"search": tag, "page": 1, "size": 10})
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "message", "totales"} <= set(cuerpo)
    assert {"id", "codigo", "nombre", "precio_venta", "stock_total", "activo"} <= set(cuerpo["data"][0])


# ---------- movimientos ----------


def test_movimientos_filtro_por_bodega_y_tipo(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    producto = _producto(cliente, _categoria(cliente), bodega, f"{tag} MOV", "2.00", "10")
    r = cliente.post(
        "/movimientos-inventario/",
        json={"tipo": "INGRESO", "bodega_id": bodega, "items": [{"producto_id": producto, "cantidad": "2"}]},
    )
    assert r.status_code == 201, r.text
    r = cliente.get("/movimientos-inventario/", params=_filtros({"field": "bodega", "op": "contains", "value": tag}))
    assert r.status_code == 200 and r.json()["total"] >= 2
    r = cliente.get(
        "/movimientos-inventario/",
        params=_filtros(
            {"field": "bodega", "op": "contains", "value": tag},
            {"field": "tipo", "op": "is", "value": "INGRESO"},
        ),
    )
    assert r.status_code == 200
    assert all(x["tipo"] == "INGRESO" for x in r.json()["data"]) and r.json()["total"] == 1


@pytest.mark.parametrize(
    "filtro",
    [
        {"field": "campo_inventado", "op": "eq", "value": "x"},
        {"field": "tipo", "op": "is", "value": "BORRAR"},
        {"field": "creado_en", "op": "contains", "value": "2026"},
        {"field": "usuario_nombre", "op": "gt", "value": "x"},
    ],
)
def test_movimientos_filtro_no_permitido_responde_400(cliente, filtro):
    r = cliente.get("/movimientos-inventario/", params=_filtros(filtro))
    assert r.status_code == 400, r.text


def test_movimientos_totales_cantidad_sobre_todo_lo_filtrado(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    producto = _producto(cliente, _categoria(cliente), bodega, f"{tag} CANT", "2.00", "10")
    for tipo, cantidad in (("INGRESO", "2"), ("INGRESO", "3"), ("SALIDA", "1")):
        r = cliente.post(
            "/movimientos-inventario/",
            json={"tipo": tipo, "bodega_id": bodega, "items": [{"producto_id": producto, "cantidad": cantidad}]},
        )
        assert r.status_code == 201, r.text
    params = _filtros({"field": "bodega", "op": "contains", "value": tag})
    r = cliente.get("/movimientos-inventario/", params={"size": 1, "page": 1, **params})
    cuerpo = r.json()
    assert cuerpo["pages"] >= 2
    ingresos, salidas = Decimal(0), Decimal(0)
    for mov in _todas_las_paginas(cliente, "/movimientos-inventario/", params):
        for linea in mov["lineas"]:
            if mov["tipo"] in ("INGRESO", "STOCK_INICIAL"):
                ingresos += Decimal(linea["cantidad"])
            elif mov["tipo"] == "SALIDA":
                salidas += Decimal(linea["cantidad"])
    assert Decimal(cuerpo["totales"]["ingresos"]) == ingresos
    assert Decimal(cuerpo["totales"]["salidas"]) == salidas == Decimal("1")
    assert "cantidad" not in cuerpo["totales"]


def test_movimientos_manuales_quedan_sin_comprobante_y_respuesta_compatible(cliente):
    tag = _etiqueta()
    bodega = _bodega(cliente, tag)
    producto = _producto(cliente, _categoria(cliente), bodega, f"{tag} COMPAT", "2.00", "10")
    cliente.post(
        "/movimientos-inventario/",
        json={"tipo": "INGRESO", "bodega_id": bodega, "items": [{"producto_id": producto, "cantidad": "1"}]},
    )
    r = cliente.get("/movimientos-inventario/", params=_filtros({"field": "bodega", "op": "contains", "value": tag}))
    cuerpo = r.json()
    assert {"data", "total", "page", "size", "pages", "message", "totales"} <= set(cuerpo)
    fila = cuerpo["data"][0]
    assert {"origen_tipo", "origen_id", "origen_numero", "tercero_nombre", "tercero_identificacion",
            "usuario_nombre", "motivo", "comprobante", "lineas"} <= set(fila)
    if fila["origen_tipo"] is None:
        assert fila["comprobante"] is None


def test_etiqueta_comprobante_legible():
    assert etiqueta_comprobante("FACTURA", "001-001-000000123") == "FACTURA 001-001-000000123"
    assert etiqueta_comprobante("COMPRA", None) == "COMPRA"
    assert etiqueta_comprobante("NOTA_CREDITO_PROVEEDOR", "001-002-000000009") == "DEVOLUCIÓN N/C 001-002-000000009"
    assert etiqueta_comprobante(None, "001-001-000000001") is None
