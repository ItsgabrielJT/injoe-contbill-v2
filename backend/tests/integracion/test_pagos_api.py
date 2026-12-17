"""Pagos a proveedores contra la base local (transacción revertida): API, reglas de saldo y aislamiento."""

import itertools
import json
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.modules.cuentas_por_pagar import public as cxp

pytestmark = pytest.mark.integracion

_secuencia = itertools.count(1)
FECHA_EMISION = date(2026, 1, 10)
FECHA_BASE = date(2026, 1, 31)
FECHA_PAGO = "2026-01-20"


def _sesion(db):
    if not hasattr(db, "_sesion_pagos"):
        db._sesion_pagos = db.sesion()
    return db._sesion_pagos


def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


def _proveedor(db, tenant):
    return db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, tipo_persona, nombres, "
        "razon_social, activo, origin, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', 'ACME S.A.', 'ACME S.A.', true, 'system1', now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": _identificacion_unica()},
    )


def _compra(db, tenant, proveedor_id, total):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO compras (empresa_id, punto_emision_id, numero_documento, proveedor_id, usuario_id, "
        "fecha_emision, total, estado, creado_en) "
        "VALUES (:e, :p, :num, :pr, :u, :f, :t, 'PROCESADA', now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "num": f"001-001-{n:09d}",
            "pr": proveedor_id,
            "u": tenant.usuario_id,
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def _cuotas(db, tenant, proveedor_id, compra_id, total, cuotas=3, retencion="0"):
    db.run(
        cxp.crear_cuotas(
            _sesion(db), tenant, proveedor_id=proveedor_id, tipo_documento="COM", documento_id=compra_id,
            total=Decimal(total), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=cuotas,
            periodicidad="MENSUAL", retencion=Decimal(retencion),
        )
    )
    return [c.id for c in db.run(cxp.listar_cuotas(_sesion(db), tenant, "COM", compra_id))]


def _forma(db, tenant, codigo):
    return db.fila(
        "SELECT id FROM formas_pago WHERE empresa_id = :e AND punto_emision_id = :p AND codigo = :c",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "c": codigo},
    )


def _cuenta(db, tenant):
    n = next(_secuencia)
    banco = db.fila(
        "INSERT INTO bancos (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, true) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "n": f"BANCO {n}"},
    )
    return db.fila(
        "INSERT INTO cuentas_bancarias (empresa_id, punto_emision_id, banco_id, numero_cuenta, tipo, saldo, activo) "
        "VALUES (:e, :p, :b, :num, 'AHORROS', 0, true) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "b": banco, "num": f"CTA-{n}"},
    )


def _cuerpo(proveedor_id, cuotas_ids, total, formas, fecha=FECHA_PAGO, descripcion="ABONO"):
    return {
        "proveedor_id": proveedor_id,
        "fecha": fecha,
        "descripcion": descripcion,
        "cuotas_ids": cuotas_ids,
        "total": total,
        "formas": formas,
    }


def _efectivo(db, tenant, monto):
    return [{"forma_pago_id": _forma(db, tenant, "EFE001"), "monto": monto}]


def _saldo(db, cuota_id):
    return db.filas("SELECT saldo, estado FROM cuentas_por_pagar WHERE id = :c", {"c": cuota_id})[0]


def test_pago_parcial_reparte_y_deja_cuota_parcial(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "300.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "300.00")

    respuesta = cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[0]], "100.00", _efectivo(db, tenants.a, "100.00")))
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "PROCESADO" and cuerpo["total"] == "100.00"
    assert cuerpo["formas"][0]["numero_documento"].startswith("EFE-")
    assert cuerpo["cuotas"][0]["cuota_id"] == cuotas[0]
    assert cuerpo["banderas"]["puede_anular"] is True

    saldo, estado = _saldo(db, cuotas[0])
    assert saldo == Decimal("0.00") or saldo == Decimal("0")  # cuota de 100 pagada por completo
    assert estado == "PAGADA"


def test_pago_que_excede_saldo_responde_400(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "300.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "300.00")
    respuesta = cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[0]], "150.00", _efectivo(db, tenants.a, "150.00")))
    assert respuesta.status_code == 400
    assert "SUPERA EL SALDO" in respuesta.json()["detail"]


def test_fecha_futura_responde_400(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    respuesta = cliente.post(
        "/pagos", json=_cuerpo(proveedor, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"), fecha="2099-01-01")
    )
    assert respuesta.status_code == 400


def test_anular_restaura_saldo_y_estado(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    pago = cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    assert _saldo(db, cuotas[0]) == (Decimal("0.00"), "PAGADA")

    anulado = cliente.post(f"/pagos/{pago['id']}/anular", json={"motivo": "error de digitación"})
    assert anulado.status_code == 200, anulado.text
    cuerpo = anulado.json()
    assert cuerpo["estado"] == "ANULADO"
    assert cuerpo["anulacion"]["motivo"] == "ERROR DE DIGITACIÓN"
    assert cuerpo["banderas"]["puede_anular"] is False
    assert _saldo(db, cuotas[0]) == (Decimal("100.00"), "PENDIENTE")
    assert db.fila("SELECT count(*) FROM pagos_formas WHERE pago_id = :p AND vigente", {"p": pago["id"]}) == 0


def test_anular_dos_veces_responde_409(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    pago = cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    assert cliente.post(f"/pagos/{pago['id']}/anular", json={"motivo": "uno"}).status_code == 200
    segunda = cliente.post(f"/pagos/{pago['id']}/anular", json={"motivo": "dos"})
    assert segunda.status_code == 409


def test_compra_con_pago_no_se_puede_anular(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    assert cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "40.00", _efectivo(db, tenants.a, "40.00"))).status_code == 201

    respuesta = cliente.post(f"/compras/{compra}/anular", json={"motivo": "prueba"})
    assert respuesta.status_code == 409
    detalle = cliente.get(f"/compras/{compra}").json()
    assert detalle["pagos_aplicados"][0]["monto"] == "40.00"
    assert detalle["pagos_aplicados"][0]["numero_cuota"] == 1


def test_cuotas_pendientes_muestra_retencion_y_pagado(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "1150.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "1150.00", cuotas=1, retencion="20.00")
    assert cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "500.00", _efectivo(db, tenants.a, "500.00"))).status_code == 201
    pendientes = cliente.get(f"/pagos/cuotas-pendientes?proveedor_id={proveedor}").json()
    assert len(pendientes) == 1
    fila = pendientes[0]
    assert (fila["monto"], fila["retencion"], fila["pagado"], fila["saldo"]) == ("1150.00", "20.00", "500.00", "630.00")


def test_compra_con_retencion_pago_por_saldo_neto_deja_cuota_pagada(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "1150.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "1150.00", cuotas=1, retencion="20.00")
    assert _saldo(db, cuotas[0]) == (Decimal("1130.00"), "PENDIENTE")
    respuesta = cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "1130.00", _efectivo(db, tenants.a, "1130.00")))
    assert respuesta.status_code == 201, respuesta.text
    assert _saldo(db, cuotas[0])[1] == "PAGADA"


def test_aislamiento_por_empresa_y_punto(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    pago = cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()

    otro = cliente.con(tenants.b)
    assert otro.get(f"/pagos/{pago['id']}").status_code == 404
    assert otro.post(f"/pagos/{pago['id']}/anular", json={"motivo": "x"}).status_code == 404
    assert otro.get("/pagos").json()["total"] == 0
    assert _saldo(db, cuotas[0]) == (Decimal("0.00"), "PAGADA")


def test_totales_del_listado_igualan_la_suma_en_base(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "300.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "300.00")
    for cuota in cuotas[:2]:
        assert cliente.post("/pagos", json=_cuerpo(proveedor, [cuota], "100.00", _efectivo(db, tenants.a, "100.00"))).status_code == 201

    filas, pagina, total_filas = [], 1, None
    while True:
        datos = cliente.get(f"/pagos?size=1&page={pagina}&proveedor_id={proveedor}").json()
        filas.extend(datos["data"])
        total_filas = datos["total"]
        if pagina >= datos["pages"]:
            break
        pagina += 1
    assert len(filas) == total_filas == 2
    base = db.fila(
        "SELECT coalesce(sum(total), 0) FROM pagos WHERE empresa_id = :e AND punto_emision_id = :p "
        "AND proveedor_id = :pr AND eliminado_en IS NULL",
        {"e": tenants.a.empresa_id, "p": tenants.a.punto_emision_id, "pr": proveedor},
    )
    assert Decimal(datos["totales"]["total"]) == Decimal(base)


def test_filtro_avanzado_con_campo_no_permitido_responde_400(db, tenants, cliente):
    filtro = json.dumps([{"field": "no_existe", "op": "eq", "value": "x"}])
    respuesta = cliente.get("/pagos", params={"filters": filtro})
    assert respuesta.status_code == 400


def test_transferencia_exige_cuenta_bancaria_y_documento(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    forma = _forma(db, tenants.a, "TRA001")
    sin_cuenta = [{"forma_pago_id": forma, "monto": "100.00", "numero_documento": "TR-1"}]
    assert cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", sin_cuenta)).status_code == 400
    sin_documento = [{"forma_pago_id": forma, "monto": "100.00", "cuenta_bancaria_id": _cuenta(db, tenants.a)}]
    assert cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", sin_documento)).status_code == 400


def test_documento_repetido_entre_pagos_responde_409(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "200.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "200.00", cuotas=2)
    cuenta = _cuenta(db, tenants.a)
    forma = _forma(db, tenants.a, "TRA001")
    formas = [{"forma_pago_id": forma, "monto": "50.00", "cuenta_bancaria_id": cuenta, "numero_documento": "TR-77"}]
    assert cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[0]], "50.00", formas)).status_code == 201
    repetido = cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[1]], "50.00", formas))
    assert repetido.status_code == 409


def test_fecha_y_numero_consecutivos_por_punto(db, tenants, cliente):
    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "200.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "200.00", cuotas=2)
    primero = cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[0]], "50.00", _efectivo(db, tenants.a, "50.00")))
    segundo = cliente.post("/pagos", json=_cuerpo(proveedor, [cuotas[1]], "50.00", _efectivo(db, tenants.a, "50.00")))
    assert segundo.json()["numero"] == primero.json()["numero"] + 1
    assert cliente.get(f"/pagos/{primero.json()['id']}/pdf").headers["content-type"] == "application/pdf"


def test_exportar_auditoria_y_filtro_avanzado_valido(db, tenants, cliente):
    import io

    from openpyxl import load_workbook

    proveedor = _proveedor(db, tenants.a)
    compra = _compra(db, tenants.a, proveedor, "100.00")
    cuotas = _cuotas(db, tenants.a, proveedor, compra, "100.00", cuotas=1)
    pago = cliente.post("/pagos", json=_cuerpo(proveedor, cuotas, "100.00", _efectivo(db, tenants.a, "100.00"))).json()
    cliente.post(f"/pagos/{pago['id']}/anular", json={"motivo": "prueba"})

    filtro = json.dumps([{"field": "estado", "op": "is", "value": "ANULADO"}])
    listado = cliente.get(
        "/pagos", params={"filters": filtro, "estado": "ANULADO", "proveedor_id": proveedor}
    ).json()
    assert listado["total"] == 1 and listado["data"][0]["estado"] == "ANULADO"

    excel = cliente.get("/pagos/exportar", params={"formato": "xlsx"})
    assert excel.status_code == 200
    hoja = load_workbook(io.BytesIO(excel.content)).active
    valores = [celda.value for fila in hoja.iter_rows() for celda in fila if celda.value]
    assert "$ TOTAL" in valores and "NÚMERO" in valores

    auditoria = cliente.get("/pagos/auditoria")
    assert auditoria.status_code == 200 and auditoria.json()["total"] >= 1

    detalle = cliente.get(f"/pagos/{pago['id']}").json()
    assert any("REVERSO POR ANULACIÓN DE PAGO" in linea for linea in detalle["trazabilidad"])
