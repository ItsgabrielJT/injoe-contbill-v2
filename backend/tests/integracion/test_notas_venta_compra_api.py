"""Notas de venta en compras: borrador, procesar (CxP tipo NVC), ingreso de stock, anulación con reverso, pagos y listado.

Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente`.
Cada prueba crea sus propios datos (sufijo único) y filtra por ellos.
"""

import json
import uuid
from dataclasses import dataclass
from decimal import Decimal

import pytest

pytestmark = pytest.mark.integracion

AUTORIZACION = "1" * 49


def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


@dataclass
class Datos:
    proveedor_id: int
    producto_id: int
    bodega_id: int
    sufijo: str


@pytest.fixture
def datos(db, tenants) -> Datos:
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    sufijo = uuid.uuid4().hex[:8].upper()
    proveedor = db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, activo) "
        "VALUES (:e, :p, :i, :n, true) RETURNING id",
        {"e": e, "p": p, "i": _identificacion_unica(), "n": f"PROVEEDOR NVC {sufijo}"},
    )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre) VALUES (:e, :p, :n) RETURNING id",
        {"e": e, "p": p, "n": f"CAT NVC {sufijo}"},
    )
    producto = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO NVC', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"N{sufijo}", "cat": categoria},
    )
    bodega = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, true) RETURNING id",
        {"e": e, "p": p, "n": f"BODEGA NVC {sufijo}"},
    )
    return Datos(proveedor, producto, bodega, sufijo)


def _linea(producto_id: int, cantidad: str = "2", precio: str = "10.00", tipo: str = "15") -> dict:
    return {
        "producto_id": producto_id,
        "descripcion": "prod",
        "cantidad": cantidad,
        "precio_unitario": precio,
        "descuento_porcentaje": "0",
        "tipo_impuesto": tipo,
    }


def _cuerpo(datos: Datos, numero: str = "1-2-45", items=None, **extra) -> dict:
    base = {
        "numero_nota": numero,
        "proveedor_id": datos.proveedor_id,
        "fecha_emision": "2026-12-01",
        "items": items if items is not None else [_linea(datos.producto_id)],
    }
    base.update(extra)
    return base


def _procesar(cliente, nota_id: int, **extra):
    cuerpo = {"numero_autorizacion": AUTORIZACION, "fecha_autorizacion_sri": "2026-12-02T10:00:00", **extra}
    return cliente.post(f"/notas-venta-compra/{nota_id}/procesar", json=cuerpo)


def _existencia(db, producto_id: int, bodega_id: int):
    fila = db.filas(
        "SELECT cantidad FROM existencias WHERE producto_id = :p AND bodega_id = :b",
        {"p": producto_id, "b": bodega_id},
    )
    return Decimal(str(fila[0][0])) if fila else Decimal("0")


def _crear_procesada(cliente, datos: Datos, numero: str = "1-2-45", **extra) -> dict:
    creada = cliente.post("/notas-venta-compra/", json=_cuerpo(datos, numero, **extra))
    assert creada.status_code == 201, creada.text
    r = _procesar(cliente, creada.json()["id"])
    assert r.status_code == 200, r.text
    return r.json()


# ---------- borrador y listado ----------


def test_crear_normaliza_numero_y_recalcula_totales(cliente, datos):
    r = cliente.post("/notas-venta-compra/", json=_cuerpo(datos, total="999.00"))
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    assert cuerpo["numero_nota"] == "001-002-000000045"
    assert cuerpo["estado"] == "BORRADOR"
    assert cuerpo["totales"]["subtotal"] == "20.00"
    assert cuerpo["totales"]["iva"] == "3.00"
    assert cuerpo["totales"]["total"] == "23.00"
    assert cuerpo["items"][0]["descripcion"] == "PROD"
    assert cuerpo["banderas"]["puede_procesar"] is True
    assert cuerpo["banderas"]["puede_anular"] is False


def test_numero_duplicado_del_mismo_proveedor_da_409(cliente, datos):
    assert cliente.post("/notas-venta-compra/", json=_cuerpo(datos)).status_code == 201
    r = cliente.post("/notas-venta-compra/", json=_cuerpo(datos))
    assert r.status_code == 409, r.text


def test_sin_autorizacion_o_fecha_no_procesa(cliente, datos):
    creada = cliente.post("/notas-venta-compra/", json=_cuerpo(datos, "1-2-46")).json()
    r = cliente.post(f"/notas-venta-compra/{creada['id']}/procesar", json={"numero_autorizacion": "123"})
    assert r.status_code == 400, r.text
    assert "AUTORIZACIÓN" in r.json()["detail"]


def test_procesar_crea_cuotas_nvc_e_ingresa_stock(cliente, datos, db):
    cuerpo = _crear_procesada(cliente, datos, "1-2-47", tipo_credito_id=None)
    assert cuerpo["estado"] == "PROCESADA"
    assert cuerpo["totales"]["total"] == "23.00"
    assert len(cuerpo["cuotas"]) == 1
    assert cuerpo["cuotas"][0]["monto"] == "23.00"
    assert cuerpo["banderas"]["puede_ingresar_stock"] is True

    # Las cuotas quedan ligadas a la nota (nota_venta_compra_id), no a una compra.
    filas = db.filas(
        "SELECT compra_id, nota_venta_compra_id FROM cuentas_por_pagar WHERE nota_venta_compra_id = :n",
        {"n": cuerpo["id"]},
    )
    assert filas == [(None, cuerpo["id"])]

    stock = cliente.post(
        f"/notas-venta-compra/{cuerpo['id']}/ingresar-stock",
        json={"lineas": [{"item_id": cuerpo["items"][0]["id"], "bodega_id": datos.bodega_id}]},
    )
    assert stock.status_code == 200, stock.text
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("2")
    mov = stock.json()["movimientos"][0]
    assert mov["tipo"] == "INGRESO"
    assert mov["descripcion"].startswith("INGRESO POR NOTA DE VENTA")


def test_listado_muestra_stock_pendiente_e_ingresado_y_totales(cliente, datos):
    nota = _crear_procesada(cliente, datos, "1-2-48")
    listado = cliente.get("/notas-venta-compra/", params={"search": "001-002-000000048"})
    assert listado.status_code == 200, listado.text
    fila = listado.json()["data"][0]
    assert fila["stock"] == "PENDIENTE"
    assert fila["saldo"] == "23.00"
    assert listado.json()["totales"]["total"] == "23.00"
    assert listado.json()["totales"]["descuento"] == "0.00"

    cliente.post(
        f"/notas-venta-compra/{nota['id']}/ingresar-stock",
        json={"lineas": [{"item_id": nota["items"][0]["id"], "bodega_id": datos.bodega_id}]},
    )
    fila = cliente.get("/notas-venta-compra/", params={"search": "001-002-000000048"}).json()["data"][0]
    assert fila["stock"] == "INGRESADO"


def test_filtro_avanzado_no_permitido_da_400(cliente, datos):
    filtro = json.dumps([{"field": "no_existe", "op": "eq", "value": "x"}])
    r = cliente.get("/notas-venta-compra/", params={"filters": filtro})
    assert r.status_code == 400, r.text


def test_listado_aislado_por_tenant(cliente, datos, tenants):
    nota = _crear_procesada(cliente, datos, "1-2-49")
    otro = cliente.con(tenants.b).get("/notas-venta-compra/", params={"search": "001-002-000000049"})
    assert otro.status_code == 200
    assert all(f["id"] != nota["id"] for f in otro.json()["data"])


# ---------- anulación con reverso ----------


def test_anular_nota_revierte_stock_y_anula_cuotas(cliente, datos, db):
    nota = _crear_procesada(cliente, datos, "1-2-50")
    cliente.post(
        f"/notas-venta-compra/{nota['id']}/ingresar-stock",
        json={"lineas": [{"item_id": nota["items"][0]["id"], "bodega_id": datos.bodega_id}]},
    )
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("2")

    r = cliente.post(f"/notas-venta-compra/{nota['id']}/anular", json={"motivo": "error en cantidades"})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["estado"] == "ANULADA"
    assert cuerpo["anulacion"]["motivo"] == "ERROR EN CANTIDADES"
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("0")
    reverso = [m for m in cuerpo["movimientos"] if m["es_reverso"]]
    assert reverso and reverso[0]["tipo"] == "SALIDA"
    assert "REVERSO POR ANULACIÓN DE NOTA DE VENTA" in reverso[0]["descripcion"]
    estados = [c["estado"] for c in cuerpo["cuotas"]]
    assert estados == ["ANULADA"]


def test_anular_sin_motivo_o_sin_stock_suficiente(cliente, datos, db):
    nota = _crear_procesada(cliente, datos, "1-2-51")
    assert cliente.post(f"/notas-venta-compra/{nota['id']}/anular", json={"motivo": "   "}).status_code == 400
    cliente.post(
        f"/notas-venta-compra/{nota['id']}/ingresar-stock",
        json={"lineas": [{"item_id": nota["items"][0]["id"], "bodega_id": datos.bodega_id}]},
    )
    # Se consume stock en otro documento: el reverso ya no alcanza.
    db.run(_consumir_stock(db, datos.producto_id, datos.bodega_id))
    r = cliente.post(f"/notas-venta-compra/{nota['id']}/anular", json={"motivo": "PRUEBA"})
    assert r.status_code == 409, r.text
    assert cliente.get(f"/notas-venta-compra/{nota['id']}").json()["estado"] == "PROCESADA"


async def _consumir_stock(db, producto_id: int, bodega_id: int):
    """Deja existencias en cero con SQL directo para forzar la falta de stock en el reverso."""
    from sqlalchemy import text

    await db.sesion().execute(
        text("UPDATE existencias SET cantidad = 0 WHERE producto_id = :p AND bodega_id = :b"),
        {"p": producto_id, "b": bodega_id},
    )


# ---------- pagos sobre NVC ----------


def _forma_efectivo(db, tenant) -> int:
    return db.fila(
        "SELECT id FROM formas_pago WHERE empresa_id = :e AND punto_emision_id = :p AND codigo = 'EFE001'",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id},
    )


def test_pago_sobre_nota_venta_compra_descuenta_saldo(cliente, datos, db, tenants):
    nota = _crear_procesada(cliente, datos, "1-2-52")
    cuota_id = nota["cuotas"][0]["id"]
    forma = _forma_efectivo(db, tenants.a)
    r = cliente.post(
        "/pagos",
        json={
            "proveedor_id": datos.proveedor_id,
            "fecha": "2026-12-03",
            "descripcion": "PAGO NVC",
            "cuotas_ids": [cuota_id],
            "total": "10.00",
            "formas": [{"forma_pago_id": forma, "monto": "10.00"}],
        },
    )
    assert r.status_code in (200, 201), r.text
    detalle = cliente.get(f"/notas-venta-compra/{nota['id']}").json()
    assert detalle["cuotas"][0]["saldo"] == "13.00"
    assert detalle["banderas"]["puede_anular"] is False
    assert detalle["pagos_aplicados"], "el pago debe aparecer en PAGOS APLICADOS"


def test_nota_con_pagos_no_se_anula(cliente, datos, db, tenants):
    nota = _crear_procesada(cliente, datos, "1-2-53")
    cuota_id = nota["cuotas"][0]["id"]
    forma = _forma_efectivo(db, tenants.a)
    pago = cliente.post(
        "/pagos",
        json={
            "proveedor_id": datos.proveedor_id,
            "fecha": "2026-12-03",
            "descripcion": "ABONO NVC",
            "cuotas_ids": [cuota_id],
            "total": "5.00",
            "formas": [{"forma_pago_id": forma, "monto": "5.00"}],
        },
    )
    assert pago.status_code in (200, 201), pago.text
    r = cliente.post(f"/notas-venta-compra/{nota['id']}/anular", json={"motivo": "PRUEBA"})
    assert r.status_code == 409, r.text
    assert "PAGOS" in r.json()["detail"]


# ---------- documento PDF y auditoría ----------


def test_pdf_y_auditoria_de_nota(cliente, datos):
    nota = _crear_procesada(cliente, datos, "1-2-54")
    pdf = cliente.get(f"/notas-venta-compra/{nota['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    auditoria = cliente.get("/notas-venta-compra/auditoria", params={"search": "001-002-000000054"})
    assert auditoria.status_code == 200
    assert auditoria.json()["total"] >= 1


def test_exportar_listado_xlsx(cliente, datos):
    _crear_procesada(cliente, datos, "1-2-55")
    r = cliente.get("/notas-venta-compra/exportar", params={"formato": "xlsx", "search": "001-002-000000055"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
