"""Resumen de cartera y estado de cuenta contra la base local (transacción revertida): API, totales, aislamiento."""

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

pytestmark = pytest.mark.integracion

FECHA_EMISION = date(2026, 1, 10)
CORTE = date(2026, 3, 1)
CORTE_TXT = "2026-03-01"


def _d(valor) -> Decimal:
    return Decimal(str(valor))


def _token() -> str:
    """Nombre único por prueba: el filtro `search` aísla los terceros creados aquí."""
    return f"RCS{uuid.uuid4().hex[:10].upper()}"


def _numero() -> int:
    return uuid.uuid4().int % 10**9


def _proveedor(db, tenant, nombre):
    return db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, tipo_persona, nombres, "
        "razon_social, activo, origin, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', :n, :n, true, 'system1', now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": f"1795{_numero():09d}", "n": nombre},
    )


def _cliente(db, tenant, nombre):
    return db.fila(
        "INSERT INTO clientes (empresa_id, punto_emision_id, identificacion, tipo_cliente, nombres, razon_social, "
        "direcciones, telefonos, correos, activo, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', :n, :n, '[]', '[]', '[]', true, now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": f"1796{_numero():09d}", "n": nombre},
    )


def _compra(db, tenant, proveedor_id, total="300.00"):
    return db.fila(
        "INSERT INTO compras (empresa_id, punto_emision_id, numero_documento, proveedor_id, usuario_id, "
        "fecha_emision, total, estado, creado_en) "
        "VALUES (:e, :p, :num, :pr, :u, :f, :t, 'PROCESADA', now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "num": f"001-001-{_numero():09d}",
            "pr": proveedor_id,
            "u": tenant.usuario_id,
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def _factura(db, tenant, cliente_id, total="150.00"):
    return db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, cliente_id, numero, tipo_receptor, estado, "
        "fecha_emision, fecha_pago, total, tipo_credito_id, creado_en) "
        "VALUES (:e, :p, :u, :c, :num, 'cliente', 'AUTORIZADA', :f, NULL, :t, NULL, now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "u": tenant.usuario_id,
            "c": cliente_id,
            "num": f"001-001-{_numero():09d}",
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def _cuota_pagar(db, tenant, proveedor, compra, numero, venc, monto, retencion="0", saldo=None, estado="PENDIENTE"):
    monto_d = Decimal(monto)
    retencion_d = Decimal(retencion)
    saldo_d = monto_d - retencion_d if saldo is None else Decimal(saldo)
    return db.fila(
        "INSERT INTO cuentas_por_pagar (empresa_id, punto_emision_id, proveedor_id, compra_id, numero_cuota, "
        "fecha_emision, fecha_vencimiento, monto, retencion, saldo, estado, moneda, creado_por, creado_en) "
        "VALUES (:e, :p, :pr, :c, :n, :fe, :fv, :m, :r, :s, CAST(:est AS estado_cuota), 'USD', :u, now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "pr": proveedor,
            "c": compra,
            "n": numero,
            "fe": FECHA_EMISION,
            "fv": venc,
            "m": monto_d,
            "r": retencion_d,
            "s": saldo_d,
            "est": estado,
            "u": tenant.usuario_id,
        },
    )


def _cuota_cobrar(db, tenant, cliente, factura, numero, venc, monto, saldo, estado="PENDIENTE"):
    return db.fila(
        "INSERT INTO cuentas_por_cobrar (empresa_id, punto_emision_id, cliente_id, factura_id, numero_cuota, "
        "fecha_emision, fecha_vencimiento, monto, saldo, estado, moneda, creado_por, creado_en) "
        "VALUES (:e, :p, :c, :f, :n, :fe, :fv, :m, :s, CAST(:est AS estado_cuota), 'USD', :u, now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "c": cliente,
            "f": factura,
            "n": numero,
            "fe": FECHA_EMISION,
            "fv": venc,
            "m": Decimal(monto),
            "s": Decimal(saldo),
            "est": estado,
            "u": tenant.usuario_id,
        },
    )


def _listar(cliente, token, extra=None):
    params = {"search": token, "fecha_corte": CORTE_TXT}
    params.update(extra or {})
    respuesta = cliente.get("/resumen-cartera/proveedores", params=params)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def test_401_sin_token(cliente):
    assert cliente.sin_token().get("/resumen-cartera/proveedores").status_code == 401
    assert cliente.sin_token().get("/resumen-cartera/clientes").status_code == 401


def test_buckets_de_antiguedad_en_las_fronteras(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    compra = _compra(db, tenants.a, prov, total="70.00")
    for numero, dias in enumerate([0, 30, 31, 60, 61, 90, 91], start=1):
        _cuota_pagar(db, tenants.a, prov, compra, numero, CORTE - timedelta(days=dias), "10.00")

    datos = _listar(cliente, token)
    assert datos["total"] == 1
    fila = datos["data"][0]
    assert fila["tercero_id"] == prov
    assert _d(fila["por_vencer"]) == 10  # 0 días: vence hoy
    assert _d(fila["vencido_1_30"]) == 10  # 30 días
    assert _d(fila["vencido_31_60"]) == 20  # 31 y 60
    assert _d(fila["vencido_61_90"]) == 20  # 61 y 90
    assert _d(fila["vencido_mas_90"]) == 10  # 91
    assert _d(fila["saldo"]) == 70
    assert fila["documentos"] == 1
    assert fila["cuotas"] == 7


def test_totales_son_la_suma_de_lo_filtrado_y_no_solo_la_pagina(cliente, db, tenants):
    token = _token()
    p1 = _proveedor(db, tenants.a, f"{token} UNO")
    p2 = _proveedor(db, tenants.a, f"{token} DOS")
    c1 = _compra(db, tenants.a, p1, total="100.00")
    c2 = _compra(db, tenants.a, p2, total="50.00")
    _cuota_pagar(db, tenants.a, p1, c1, 1, CORTE - timedelta(days=40), "100.00", retencion="10.00", saldo="90.00")
    _cuota_pagar(db, tenants.a, p2, c2, 1, CORTE + timedelta(days=5), "50.00")

    datos = _listar(cliente, token)
    filas = datos["data"]
    assert datos["total"] == 2
    totales = datos["totales"]
    for campo in ("total", "pagado", "retencion", "saldo", "por_vencer", "vencido_1_30", "vencido_31_60", "vencido_61_90", "vencido_mas_90"):
        assert _d(totales[campo]) == sum((_d(f[campo]) for f in filas), Decimal("0")), campo
    assert _d(totales["total"]) == 150
    assert _d(totales["retencion"]) == 10
    assert _d(totales["saldo"]) == 140
    assert _d(totales["por_vencer"]) == 50
    assert _d(totales["vencido_31_60"]) == 90
    assert totales["documentos"] == 2

    pagina = _listar(cliente, token, {"size": 1, "page": 2})
    assert len(pagina["data"]) == 1
    assert pagina["pages"] == 2
    assert _d(pagina["totales"]["saldo"]) == 140  # los totales cubren todo lo filtrado, no la página


def test_anuladas_no_suman_y_retencion_se_muestra_en_proveedores(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    c1 = _compra(db, tenants.a, prov, total="100.00")
    c2 = _compra(db, tenants.a, prov, total="500.00")
    _cuota_pagar(db, tenants.a, prov, c1, 1, CORTE - timedelta(days=10), "100.00", retencion="20.00")
    _cuota_pagar(db, tenants.a, prov, c2, 1, CORTE - timedelta(days=10), "500.00", saldo="0", estado="ANULADA")

    fila = _listar(cliente, token)["data"][0]
    assert _d(fila["total"]) == 100
    assert _d(fila["retencion"]) == 20
    assert _d(fila["pagado"]) == 0
    assert _d(fila["saldo"]) == 80
    assert _d(fila["vencido_1_30"]) == 80
    assert fila["documentos"] == 1
    assert fila["cuotas"] == 1


def test_solo_con_saldo_es_el_valor_por_defecto(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    compra = _compra(db, tenants.a, prov)
    _cuota_pagar(db, tenants.a, prov, compra, 1, CORTE, "300.00", saldo="0", estado="PAGADA")

    assert _listar(cliente, token)["total"] == 0
    assert _listar(cliente, token, {"solo_con_saldo": "false"})["total"] == 1


def test_filtro_avanzado_con_lista_blanca(cliente, db, tenants):
    token = _token()
    grande = _proveedor(db, tenants.a, f"{token} GRANDE")
    chico = _proveedor(db, tenants.a, f"{token} CHICO")
    cg = _compra(db, tenants.a, grande)
    cc = _compra(db, tenants.a, chico)
    _cuota_pagar(db, tenants.a, grande, cg, 1, CORTE + timedelta(days=5), "150.00")
    _cuota_pagar(db, tenants.a, chico, cc, 1, CORTE + timedelta(days=5), "50.00")

    filtro = json.dumps([{"field": "saldo", "op": "gte", "value": "100"}])
    datos = _listar(cliente, token, {"filters": filtro})
    assert datos["total"] == 1
    assert datos["data"][0]["tercero_id"] == grande

    campo_no_permitido = json.dumps([{"field": "campo_inexistente", "op": "eq", "value": "x"}])
    assert cliente.get("/resumen-cartera/proveedores", params={"filters": campo_no_permitido}).status_code == 400
    operador_no_valido = json.dumps([{"field": "saldo", "op": "contains", "value": "x"}])
    assert cliente.get("/resumen-cartera/proveedores", params={"filters": operador_no_valido}).status_code == 400


def test_estado_de_cuenta_proveedor_con_retencion_y_saldo_corrido(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    compra = _compra(db, tenants.a, prov, total="300.00")
    _cuota_pagar(db, tenants.a, prov, compra, 1, date(2026, 2, 10), "100.00", retencion="10.00")
    _cuota_pagar(db, tenants.a, prov, compra, 2, date(2026, 3, 10), "100.00")
    _cuota_pagar(db, tenants.a, prov, compra, 3, date(2026, 4, 10), "100.00")

    ruta = f"/resumen-cartera/proveedores/{prov}/estado-cuenta"
    respuesta = cliente.get(ruta, params={"fecha_hasta": CORTE_TXT})
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    assert datos["tercero"]["id"] == prov
    assert datos["tercero"]["tipo"] == "PROVEEDOR"
    assert _d(datos["cargos"]) == 300
    assert _d(datos["abonos"]) == 10
    assert _d(datos["saldo_inicial"]) == 0
    assert _d(datos["saldo_final"]) == 290
    assert _d(datos["saldo_pendiente_cuotas"]) == 290
    assert [m["tipo"] for m in datos["movimientos"]] == ["DOCUMENTO", "RETENCIÓN"]
    assert [(m["documento_tipo"], m["documento_id"]) for m in datos["movimientos"]] == [
        ("COMPRA", compra),
        ("RETENCION", compra),
    ]
    assert [_d(m["saldo"]) for m in datos["movimientos"]] == [300, 290]
    pendientes = {p["numero_cuota"]: p for p in datos["cuotas_pendientes"]}
    assert pendientes[1]["cartera"] == "1_30"
    assert pendientes[1]["dias"] == 19
    assert pendientes[2]["cartera"] == "POR_VENCER"
    assert pendientes[3]["cartera"] == "POR_VENCER"

    # Desde febrero: lo anterior entra como saldo inicial y no aparecen movimientos en el rango.
    desde = cliente.get(ruta, params={"fecha_desde": "2026-02-01", "fecha_hasta": CORTE_TXT}).json()
    assert _d(desde["saldo_inicial"]) == 290
    assert desde["movimientos"] == []
    assert _d(desde["saldo_final"]) == 290


def test_estado_de_cuenta_errores_y_aislamiento(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    compra = _compra(db, tenants.a, prov)
    _cuota_pagar(db, tenants.a, prov, compra, 1, CORTE, "300.00")
    ruta = f"/resumen-cartera/proveedores/{prov}/estado-cuenta"

    rango = cliente.get(ruta, params={"fecha_desde": "2026-03-02", "fecha_hasta": CORTE_TXT})
    assert rango.status_code == 400
    assert cliente.get("/resumen-cartera/proveedores/999999999/estado-cuenta").status_code == 404
    assert cliente.con(tenants.b).get(ruta).status_code == 404
    assert cliente.con(tenants.b).get("/resumen-cartera/proveedores", params={"search": token}).json()["total"] == 0


def test_pdf_del_estado_y_exportaciones(cliente, db, tenants):
    token = _token()
    prov = _proveedor(db, tenants.a, token)
    compra = _compra(db, tenants.a, prov)
    _cuota_pagar(db, tenants.a, prov, compra, 1, CORTE + timedelta(days=5), "300.00")

    estado_pdf = cliente.get(f"/resumen-cartera/proveedores/{prov}/estado-cuenta", params={"formato": "pdf"})
    assert estado_pdf.status_code == 200
    assert estado_pdf.headers["content-type"] == "application/pdf"
    assert estado_pdf.content[:4] == b"%PDF"

    listado_pdf = cliente.get("/resumen-cartera/proveedores/exportar", params={"formato": "pdf", "search": token, "fecha_corte": CORTE_TXT})
    assert listado_pdf.status_code == 200
    assert listado_pdf.content[:4] == b"%PDF"

    listado_xlsx = cliente.get("/resumen-cartera/proveedores/exportar", params={"search": token, "fecha_corte": CORTE_TXT})
    assert listado_xlsx.status_code == 200
    assert listado_xlsx.content[:2] == b"PK"


def test_clientes_sin_retencion_y_estado_de_cuenta(cliente, db, tenants):
    token = _token()
    cli = _cliente(db, tenants.a, token)
    factura = _factura(db, tenants.a, cli, total="150.00")
    _cuota_cobrar(db, tenants.a, cli, factura, 1, CORTE - timedelta(days=40), "100.00", "100.00")
    _cuota_cobrar(db, tenants.a, cli, factura, 2, CORTE + timedelta(days=10), "50.00", "50.00")

    datos = cliente.get("/resumen-cartera/clientes", params={"search": token, "fecha_corte": CORTE_TXT}).json()
    assert datos["total"] == 1
    fila = datos["data"][0]
    assert fila["tercero_id"] == cli
    assert fila["retencion"] is None
    assert _d(fila["total"]) == 150
    assert _d(fila["pagado"]) == 0
    assert _d(fila["saldo"]) == 150
    assert _d(fila["por_vencer"]) == 50
    assert _d(fila["vencido_31_60"]) == 100
    assert datos["totales"]["retencion"] is None

    estado = cliente.get(f"/resumen-cartera/clientes/{cli}/estado-cuenta", params={"fecha_hasta": CORTE_TXT}).json()
    assert estado["tercero"]["tipo"] == "CLIENTE"
    assert [m["tipo"] for m in estado["movimientos"]] == ["DOCUMENTO"]
    assert _d(estado["saldo_final"]) == 150
    assert cliente.get("/resumen-cartera/clientes/exportar", params={"search": token, "formato": "pdf"}).content[:4] == b"%PDF"
