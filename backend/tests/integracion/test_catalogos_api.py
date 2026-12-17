"""Catálogos, grupos de proveedor, agente de retención y siembra por punto (contra la app, con rollback)."""

import uuid
from decimal import Decimal

import pytest

from app.modules.catalogos import public
from app.modules.catalogos.domain.entities import Catalogo

def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores o clientes de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


pytestmark = pytest.mark.integracion


def test_401_sin_token(cliente):
    assert cliente.sin_token().get("/tipos-credito/").status_code == 401
    assert cliente.sin_token().post("/bancos/", json={"nombre": "X"}).status_code == 401
    assert cliente.sin_token().get("/sustentos-tributarios/").status_code == 401
    assert cliente.sin_token().get("/configuracion/agente-retencion").status_code == 401


def test_semillas_por_punto_y_sustentos(cliente):
    datos = cliente.get("/tipos-credito/?size=50").json()
    assert datos["total"] >= 6  # semillas del punto (QA puede sumar más)
    assert any(x["nombre"] == "CONTADO" and x["cuotas"] == 1 for x in datos["data"])
    sustentos = cliente.get("/sustentos-tributarios/?size=50").json()
    assert sustentos["total"] >= 10  # semillas globales
    assert cliente.get("/sustentos-tributarios/1").json()["data"]["codigo"] == "01"
    assert cliente.get("/sustentos-tributarios/8").json()["data"]["descripcion"].startswith("VALOR PAGADO")
    assert cliente.post("/sustentos-tributarios/", json={"codigo": "11"}).status_code in (404, 405)


def test_crud_banco_y_auditoria(cliente, tenants):
    r = cliente.post("/bancos/", json={"nombre": "  banco test  "})
    assert r.status_code == 201, r.text
    banco = r.json()["data"]
    assert banco["nombre"] == "BANCO TEST"
    assert banco["creado_por_nombre"] == tenants.a.nombre_usuario
    bid = banco["id"]

    assert cliente.post("/bancos/", json={"nombre": "BANCO TEST"}).status_code == 409

    r = cliente.put(f"/bancos/{bid}", json={"nombre": "banco editado"})
    assert r.status_code == 200 and r.json()["data"]["nombre"] == "BANCO EDITADO"
    assert r.json()["data"]["actualizado_por_nombre"] == tenants.a.nombre_usuario

    assert cliente.get(f"/bancos/{bid}").status_code == 200
    assert cliente.get("/bancos/999999").status_code == 404

    r = cliente.patch(f"/bancos/{bid}/desactivar")
    assert r.status_code == 200 and r.json()["data"]["activo"] is False
    assert any(x["id"] == bid for x in cliente.get("/bancos/?activo=false").json()["data"])
    assert cliente.patch(f"/bancos/{bid}/activar").json()["data"]["activo"] is True
    assert any(x["id"] == bid for x in cliente.get("/bancos/?search=editado").json()["data"])


def test_cuentas_bancarias_y_banco_en_uso(cliente, tenants):
    bid = cliente.post("/bancos/", json={"nombre": "banco cuenta"}).json()["data"]["id"]
    r = cliente.post("/cuentas-bancarias/", json={"banco_id": bid, "numero_cuenta": "123-4", "tipo": "ahorros", "saldo": "150.5"})
    assert r.status_code == 201, r.text
    cuenta = r.json()["data"]
    assert cuenta["tipo"] == "AHORROS" and cuenta["banco_nombre"] == "BANCO CUENTA"
    cid = cuenta["id"]

    assert cliente.post("/cuentas-bancarias/", json={"banco_id": bid, "numero_cuenta": "123-4", "tipo": "CORRIENTE"}).status_code == 409
    assert cliente.post("/cuentas-bancarias/", json={"banco_id": 999999, "numero_cuenta": "1", "tipo": "CORRIENTE"}).status_code == 400
    assert cliente.post("/cuentas-bancarias/", json={"banco_id": bid, "numero_cuenta": "9", "tipo": "PLAZO"}).status_code == 400

    r = cliente.put(f"/cuentas-bancarias/{cid}", json={"saldo": "200"})
    assert r.status_code == 200
    assert r.json()["data"]["numero_cuenta"] == "123-4" and r.json()["data"]["tipo"] == "AHORROS"
    assert Decimal(str(r.json()["data"]["saldo"])) == Decimal("200")

    assert cliente.delete(f"/bancos/{bid}").status_code == 409
    assert cliente.delete(f"/cuentas-bancarias/{cid}").status_code == 204
    assert cliente.get(f"/cuentas-bancarias/{cid}").status_code == 404
    fila = next(x for x in cliente.get("/cuentas-bancarias/auditoria?size=50").json()["data"] if x["id"] == cid)
    assert fila["eliminado_por_nombre"] == tenants.a.nombre_usuario and fila["eliminado_en"] is not None
    assert cliente.delete(f"/bancos/{bid}").status_code == 204


def test_grupos_proveedor_codigo_incremental_y_en_uso(cliente):
    g1 = cliente.post("/grupos-proveedor/", json={"nombre": "grupo uno"})
    g2 = cliente.post("/grupos-proveedor/", json={"nombre": "grupo dos", "descripcion": "desc"})
    # La base local puede tener grupos previos: se comprueba el incremento, no el valor absoluto.
    base = int(g1.json()["data"]["codigo"].removeprefix("PRV-"))
    assert g2.json()["data"]["codigo"] == f"PRV-{base + 1:04d}"
    id1, id2 = g1.json()["data"]["id"], g2.json()["data"]["id"]

    assert cliente.delete(f"/grupos-proveedor/{id1}").status_code == 204
    g3 = cliente.post("/grupos-proveedor/", json={"nombre": "grupo tres"})
    assert g3.json()["data"]["codigo"] == f"PRV-{base + 2:04d}"
    id3 = g3.json()["data"]["id"]

    r = cliente.post("/proveedores/", json={"identificacion": _identificacion_unica(), "nombres": "PROVEEDOR PRUEBA", "grupo_proveedor_id": id2})
    assert r.status_code == 201, r.text
    assert r.json()["data"]["grupo_proveedor_nombre"] == "GRUPO DOS"
    pid = r.json()["data"]["id"]
    assert cliente.get(f"/proveedores/{pid}").json()["data"]["grupo_proveedor_id"] == id2
    assert any(x["id"] == pid and x["grupo_proveedor_nombre"] == "GRUPO DOS" for x in cliente.get("/proveedores/?size=50").json()["data"])

    assert cliente.delete(f"/grupos-proveedor/{id2}").status_code == 409

    r = cliente.put(f"/proveedores/{pid}", json={"grupo_proveedor_id": id3})
    assert r.json()["data"]["grupo_proveedor_id"] == id3
    r = cliente.put(f"/proveedores/{pid}", json={"nombres": "PROVEEDOR PRUEBA 2"})
    assert r.json()["data"]["grupo_proveedor_id"] == id3
    r = cliente.put(f"/proveedores/{pid}", json={"grupo_proveedor_id": None})
    assert r.json()["data"]["grupo_proveedor_id"] is None

    assert cliente.post("/proveedores/", json={"identificacion": _identificacion_unica(), "nombres": "OTRO PROV", "grupo_proveedor_id": 999999}).status_code == 400


def test_retenciones_tipos_credito_y_validaciones(cliente):
    r = cliente.post("/tipos-retencion/", json={"tipo": "IVA", "codigo_sri": "99", "porcentaje": 5, "nombre": "IVA 5 PRUEBA"})
    assert r.status_code == 201 and Decimal(str(r.json()["data"]["porcentaje"])) == Decimal("5")
    rid = r.json()["data"]["id"]
    assert cliente.post("/tipos-retencion/", json={"tipo": "IVA", "codigo_sri": "2", "porcentaje": 70, "nombre": "DUP"}).status_code == 409
    assert cliente.post("/tipos-retencion/", json={"tipo": "IVA", "codigo_sri": "8", "porcentaje": 101, "nombre": "X"}).status_code == 422
    assert cliente.post("/tipos-retencion/", json={"tipo": "ICE", "codigo_sri": "8", "porcentaje": 1, "nombre": "X"}).status_code == 400
    assert cliente.post("/tipos-credito/", json={"nombre": "PLAN", "cuotas": 361, "periodicidad": "MENSUAL"}).status_code == 422
    assert cliente.post("/tipos-credito/", json={"nombre": "PLAN", "cuotas": 5, "periodicidad": "ANUAL"}).status_code == 400
    r = cliente.post("/tipos-credito/", json={"nombre": "plan 5", "cuotas": 5, "periodicidad": "MENSUAL"})
    assert r.status_code == 201 and r.json()["data"]["nombre"] == "PLAN 5"
    assert cliente.delete(f"/tipos-retencion/{rid}").status_code == 204


def test_agente_retencion(cliente):
    assert cliente.get("/configuracion/agente-retencion").json()["data"]["es_agente_retencion"] is False
    assert cliente.put("/configuracion/agente-retencion", json={"es_agente_retencion": True}).json()["data"]["es_agente_retencion"] is True
    assert cliente.get("/configuracion/agente-retencion").json()["data"]["es_agente_retencion"] is True
    assert cliente.put("/configuracion/agente-retencion", json={"es_agente_retencion": False}).json()["data"]["es_agente_retencion"] is False
    assert cliente.get("/empresa/").status_code == 200


def test_aislamiento_entre_tenants(cliente, tenants):
    bid = cliente.post("/bancos/", json={"nombre": "BANCO DE A"}).json()["data"]["id"]
    gid = cliente.post("/grupos-proveedor/", json={"nombre": "grupo a"}).json()["data"]["id"]
    b = cliente.con(tenants.b)

    assert not any(x["id"] == bid for x in b.get("/bancos/?size=50").json()["data"])
    assert not any(x["id"] == gid for x in b.get("/grupos-proveedor/?size=50").json()["data"])
    assert b.get(f"/grupos-proveedor/{gid}").status_code == 404
    assert b.put(f"/grupos-proveedor/{gid}", json={"nombre": "HACK"}).status_code == 404
    assert b.delete(f"/grupos-proveedor/{gid}").status_code == 404
    assert b.patch(f"/grupos-proveedor/{gid}/desactivar").status_code == 404
    assert b.post("/grupos-proveedor/", json={"nombre": "grupo b"}).json()["data"]["codigo"] == "PRV-0001"
    assert b.post("/proveedores/", json={"identificacion": _identificacion_unica(), "nombres": "PROV B", "grupo_proveedor_id": gid}).status_code == 400
    assert b.post("/cuentas-bancarias/", json={"banco_id": bid, "numero_cuenta": "B1", "tipo": "AHORROS"}).status_code == 400
    assert b.get("/tipos-credito/?size=50").json()["total"] == 0  # el punto B no tiene semillas hasta sembrarse


def test_siembra_de_punto_nuevo_es_idempotente(db, tenants):
    """Un punto nuevo recibe tipos de crédito, bancos y retenciones. Repetir la siembra no duplica."""
    sesion = db.sesion()
    db.run(public.sembrar_catalogos_punto(sesion, tenants.b.punto_emision_id))
    db.run(public.sembrar_catalogos_punto(sesion, tenants.b.punto_emision_id))
    conteos = db.filas(
        "SELECT (SELECT COUNT(*) FROM tipos_credito WHERE punto_emision_id = :p), "
        "(SELECT COUNT(*) FROM bancos WHERE punto_emision_id = :p), "
        "(SELECT COUNT(*) FROM tipos_retencion WHERE punto_emision_id = :p)",
        {"p": tenants.b.punto_emision_id},
    )[0]
    assert conteos == (6, 10, 10)


def test_public_funciones(db, tenants):
    sesion = db.sesion()
    tc = db.run(public.obtener_tipo_credito(sesion, tenants.a.empresa_id, tenants.a.punto_emision_id, 1))
    assert tc is not None and tc.nombre == "CONTADO" and tc.cuotas == 1
    assert db.run(public.obtener_tipo_credito(sesion, tenants.b.empresa_id, tenants.b.punto_emision_id, 1)) is None
    sus = db.run(public.obtener_sustento_tributario(sesion, 1))
    assert sus is not None and sus.codigo == "01"
    assert db.run(public.obtener_tipo_retencion(sesion, tenants.a.empresa_id, tenants.a.punto_emision_id, 999999)) is None
    assert db.run(public.obtener_cuenta_bancaria(sesion, tenants.a.empresa_id, tenants.a.punto_emision_id, 999999)) is None
    assert Catalogo.GRUPOS_PROVEEDOR.value == "grupos-proveedor"
