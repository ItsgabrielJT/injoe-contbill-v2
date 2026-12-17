"""Cobros a clientes contra la base local (transacción revertida): API, reglas de saldo, aislamiento y cancelación.

Espejo de test_pagos_api. Todo listado se filtra por el cliente que crea la prueba, nunca por el tenant entero.
"""

import itertools
import json
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.modules.cuentas_por_cobrar import public as cxc

pytestmark = pytest.mark.integracion

_secuencia = itertools.count(1)
FECHA_EMISION = date(2026, 1, 10)
FECHA_BASE = date(2026, 1, 31)
FECHA_COBRO = "2026-01-20"


def _sesion(db):
    if not hasattr(db, "_sesion_cobros"):
        db._sesion_cobros = db.sesion()
    return db._sesion_cobros


def _identificacion():
    return "1791" + str(uuid.uuid4().int % 10**9).zfill(9)


def _cliente_de_prueba(db, tenant, nombre="CLIENTE COBROS"):
    return db.fila(
        "INSERT INTO clientes (empresa_id, punto_emision_id, identificacion, tipo_cliente, nombres, razon_social, "
        "direcciones, telefonos, correos, activo, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', :n, :n, '[]', '[]', '[]', true, now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": _identificacion(), "n": nombre},
    )


def _factura(db, tenant, cliente_id, total):
    """Factura AUTORIZADA de contado con cliente (genera CxC igual que la automática)."""
    numero = f"002-{uuid.uuid4().int % 10**9:09d}"
    return db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, cliente_id, numero, tipo_receptor, estado, "
        "fecha_emision, fecha_pago, total, creado_en) "
        "VALUES (:e, :p, :u, :c, :num, 'cliente', 'AUTORIZADA', :f, NULL, :t, now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "u": tenant.usuario_id,
            "c": cliente_id,
            "num": numero,
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def _cuotas(db, tenant, factura_id, total, cuotas=3):
    db.run(
        cxc.crear_cuotas(
            _sesion(db), tenant, factura_id=factura_id, total=Decimal(total), fecha_emision=FECHA_EMISION,
            fecha_base=FECHA_BASE, cuotas=cuotas, periodicidad="MENSUAL",
        )
    )
    return [c.id for c in db.run(cxc.listar_cuotas(_sesion(db), tenant, factura_id))]


def _forma(db, tenant, codigo):
    return db.fila(
        "SELECT id FROM formas_pago WHERE empresa_id = :e AND punto_emision_id = :p AND codigo = :c",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "c": codigo},
    )


def _cuenta(db, tenant):
    n = next(_secuencia)
    banco = db.fila(
        "INSERT INTO bancos (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, true) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "n": f"BANCO COBROS {n}"},
    )
    return db.fila(
        "INSERT INTO cuentas_bancarias (empresa_id, punto_emision_id, banco_id, numero_cuenta, tipo, saldo, activo) "
        "VALUES (:e, :p, :b, :num, 'AHORROS', 0, true) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "b": banco, "num": f"CTA-COB-{n}"},
    )


def _cuerpo(cliente_id, cuotas_ids, total, formas, fecha=FECHA_COBRO, descripcion="ABONO"):
    return {
        "cliente_id": cliente_id,
        "fecha": fecha,
        "descripcion": descripcion,
        "cuotas_ids": cuotas_ids,
        "total": total,
        "formas": formas,
    }


def _efectivo(db, tenant, monto):
    return [{"forma_pago_id": _forma(db, tenant, "EFE001"), "monto": monto}]


def _saldo(db, cuota_id):
    return db.filas("SELECT saldo, estado FROM cuentas_por_cobrar WHERE id = :c", {"c": cuota_id})[0]


def test_cobro_parcial_reparte_y_deja_cuota_parcial(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "300.00")
    cuotas = _cuotas(db, tenants.a, factura, "300.00", cuotas=3)

    respuesta = cliente.post("/cobros", json=_cuerpo(cli, [cuotas[0]], "100.00", _efectivo(db, tenants.a, "100.00")))
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "PROCESADO" and cuerpo["total"] == "100.00"
    assert cuerpo["formas"][0]["numero_documento"].startswith("EFE-")
    assert cuerpo["cuotas"][0]["cuota_id"] == cuotas[0]
    assert cuerpo["cliente"]["id"] == cli
    assert cuerpo["banderas"]["puede_anular"] is True
    assert cuerpo["trazabilidad"][0].startswith("COBRO A CLIENTE 000000001 · ")
    assert cuerpo["trazabilidad"][0].endswith(
        f"CLIENTE: {cuerpo['cliente']['nombre'].upper()} · USUARIO: {cuerpo['procesado']['por'].upper()}"
    )

    saldo, estado = _saldo(db, cuotas[0])
    assert saldo == Decimal("0.00") or saldo == Decimal("0")  # cuota de 100 cobrada por completo
    assert estado == "PAGADA"


def test_cobro_que_excede_saldo_responde_400(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "300.00")
    cuotas = _cuotas(db, tenants.a, factura, "300.00", cuotas=3)
    respuesta = cliente.post("/cobros", json=_cuerpo(cli, [cuotas[0]], "150.00", _efectivo(db, tenants.a, "150.00")))
    assert respuesta.status_code == 400
    assert "SUPERA EL SALDO" in respuesta.json()["detail"]


def test_fecha_futura_responde_400(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    respuesta = cliente.post(
        "/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"), fecha="2099-01-01")
    )
    assert respuesta.status_code == 400


def test_cuota_de_otro_cliente_responde_400(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    otro = _cliente_de_prueba(db, tenants.a, nombre="OTRO CLIENTE")
    factura = _factura(db, tenants.a, otro, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    respuesta = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00")))
    assert respuesta.status_code == 400
    assert _saldo(db, cuotas[0]) == (Decimal("100.00"), "PENDIENTE")


def test_anular_restaura_saldo_y_estado(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    cobro = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    assert _saldo(db, cuotas[0]) == (Decimal("0.00"), "PAGADA")

    anulado = cliente.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "error de digitación"})
    assert anulado.status_code == 200, anulado.text
    cuerpo = anulado.json()
    assert cuerpo["estado"] == "ANULADO"
    assert cuerpo["anulacion"]["motivo"] == "ERROR DE DIGITACIÓN"
    assert cuerpo["banderas"]["puede_anular"] is False
    assert any(linea.startswith("REVERSO POR ANULACIÓN DE COBRO") for linea in cuerpo["trazabilidad"])
    assert _saldo(db, cuotas[0]) == (Decimal("100.00"), "PENDIENTE")
    assert db.fila("SELECT count(*) FROM cobros_formas WHERE cobro_id = :c AND vigente", {"c": cobro["id"]}) == 0


def test_anular_dos_veces_responde_409(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    cobro = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    assert cliente.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "uno"}).status_code == 200
    segunda = cliente.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "dos"})
    assert segunda.status_code == 409


def test_factura_con_cobro_vigente_no_se_cancela_y_al_anular_el_cobro_si(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    cobro = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "40.00", _efectivo(db, tenants.a, "40.00"))).json()
    assert cobro["estado"] == "PROCESADO"

    bloqueada = cliente.post(f"/facturas/{factura}/cancelar", json={"motivo": "PRUEBA"})
    assert bloqueada.status_code == 409, bloqueada.text
    assert db.fila("SELECT estado::text FROM facturas WHERE id = :f", {"f": factura}) == "AUTORIZADA"
    detalle = cliente.get(f"/facturas/{factura}").json()["data"]
    assert detalle["cobros_aplicados"][0]["cobro_id"] == cobro["id"]
    assert detalle["cobros_aplicados"][0]["numero"] == 1
    assert detalle["cobros_aplicados"][0]["numero_cuota"] == 1

    assert cliente.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "ERROR DE COBRO"}).status_code == 200
    liberada = cliente.post(f"/facturas/{factura}/cancelar", json={"motivo": "ERROR DE CLIENTE"})
    assert liberada.status_code == 200, liberada.text
    assert liberada.json()["data"]["estado"] == "CANCELADA"


def test_cuotas_pendientes_muestra_cobrado_y_saldo(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "300.00")
    cuotas = _cuotas(db, tenants.a, factura, "300.00", cuotas=1)
    assert cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).status_code == 201
    pendientes = cliente.get(f"/cobros/cuotas-pendientes?cliente_id={cli}").json()
    assert len(pendientes) == 1
    fila = pendientes[0]
    assert (fila["monto"], fila["pagado"], fila["saldo"], fila["retencion"]) == ("300.00", "100.00", "200.00", "0.00")


def test_aislamiento_por_empresa_y_punto(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    cobro = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()

    otro = cliente.con(tenants.b)
    assert otro.get(f"/cobros/{cobro['id']}").status_code == 404
    assert otro.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "x"}).status_code == 404
    assert otro.get(f"/cobros?cliente_id={cli}").json()["total"] == 0
    assert _saldo(db, cuotas[0]) == (Decimal("0.00"), "PAGADA")


def test_totales_del_listado_igualan_la_suma_en_base(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "300.00")
    cuotas = _cuotas(db, tenants.a, factura, "300.00", cuotas=3)
    for cuota in cuotas[:2]:
        assert cliente.post("/cobros", json=_cuerpo(cli, [cuota], "100.00", _efectivo(db, tenants.a, "100.00"))).status_code == 201

    filas, pagina, total_filas = [], 1, None
    while True:
        datos = cliente.get(f"/cobros?size=1&page={pagina}&cliente_id={cli}").json()
        filas.extend(datos["data"])
        total_filas = datos["total"]
        if pagina >= datos["pages"]:
            break
        pagina += 1
    assert len(filas) == total_filas == 2
    base = db.fila(
        "SELECT coalesce(sum(total), 0) FROM cobros WHERE empresa_id = :e AND punto_emision_id = :p "
        "AND cliente_id = :c AND eliminado_en IS NULL",
        {"e": tenants.a.empresa_id, "p": tenants.a.punto_emision_id, "c": cli},
    )
    assert Decimal(datos["totales"]["total"]) == Decimal(base)


def test_filtro_avanzado_con_campo_no_permitido_responde_400(db, tenants, cliente):
    filtro = json.dumps([{"field": "no_existe", "op": "eq", "value": "x"}])
    respuesta = cliente.get("/cobros", params={"filters": filtro})
    assert respuesta.status_code == 400


def test_transferencia_exige_cuenta_bancaria_y_documento(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    forma = _forma(db, tenants.a, "TRA001")
    sin_cuenta = [{"forma_pago_id": forma, "monto": "100.00", "numero_documento": "TR-1"}]
    assert cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", sin_cuenta)).status_code == 400
    sin_documento = [{"forma_pago_id": forma, "monto": "100.00", "cuenta_bancaria_id": _cuenta(db, tenants.a)}]
    assert cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", sin_documento)).status_code == 400


def test_documento_repetido_entre_cobros_responde_409(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "200.00")
    cuotas = _cuotas(db, tenants.a, factura, "200.00", cuotas=2)
    cuenta = _cuenta(db, tenants.a)
    forma = _forma(db, tenants.a, "TRA001")
    documento = f"TR-{uuid.uuid4().hex[:8]}"
    formas = [{"forma_pago_id": forma, "monto": "50.00", "cuenta_bancaria_id": cuenta, "numero_documento": documento}]
    assert cliente.post("/cobros", json=_cuerpo(cli, [cuotas[0]], "50.00", formas)).status_code == 201
    repetido = cliente.post("/cobros", json=_cuerpo(cli, [cuotas[1]], "50.00", formas))
    assert repetido.status_code == 409


def test_fecha_y_numero_consecutivos_por_punto_y_pdf(db, tenants, cliente):
    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "200.00")
    cuotas = _cuotas(db, tenants.a, factura, "200.00", cuotas=2)
    primero = cliente.post("/cobros", json=_cuerpo(cli, [cuotas[0]], "50.00", _efectivo(db, tenants.a, "50.00")))
    segundo = cliente.post("/cobros", json=_cuerpo(cli, [cuotas[1]], "50.00", _efectivo(db, tenants.a, "50.00")))
    assert segundo.json()["numero"] == primero.json()["numero"] + 1
    assert cliente.get(f"/cobros/{primero.json()['id']}/pdf").headers["content-type"] == "application/pdf"


def test_exportar_auditoria_y_filtro_avanzado_valido(db, tenants, cliente):
    import io

    from openpyxl import load_workbook

    cli = _cliente_de_prueba(db, tenants.a)
    factura = _factura(db, tenants.a, cli, "100.00")
    cuotas = _cuotas(db, tenants.a, factura, "100.00", cuotas=1)
    cobro = cliente.post("/cobros", json=_cuerpo(cli, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    cliente.post(f"/cobros/{cobro['id']}/anular", json={"motivo": "prueba"})

    filtro = json.dumps([{"field": "estado", "op": "is", "value": "ANULADO"}])
    listado = cliente.get(
        "/cobros", params={"filters": filtro, "estado": "ANULADO", "cliente_id": cli}
    ).json()
    assert listado["total"] == 1 and listado["data"][0]["estado"] == "ANULADO"

    excel = cliente.get("/cobros/exportar", params={"formato": "xlsx"})
    assert excel.status_code == 200
    hoja = load_workbook(io.BytesIO(excel.content)).active
    valores = [celda.value for fila in hoja.iter_rows() for celda in fila if celda.value]
    assert "$ TOTAL" in valores and "NÚMERO" in valores

    auditoria = cliente.get("/cobros/auditoria")
    assert auditoria.status_code == 200 and auditoria.json()["total"] >= 1

    detalle = cliente.get(f"/cobros/{cobro['id']}").json()
    assert any("REVERSO POR ANULACIÓN DE COBRO" in linea for linea in detalle["trazabilidad"])
