"""Compras y proveedores: defaults del proveedor (precarga de retenciones), reglas de agente de retención y cálculo.

Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente`.
La tabla `proveedor_tipos_retencion` se crea dentro de esa transacción si la migración aún no está aplicada.
"""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integracion

AUTORIZACION = "1" * 49

DDL_PROVEEDOR_TIPOS_RETENCION = """
CREATE TABLE IF NOT EXISTS proveedor_tipos_retencion (
    proveedor_id integer NOT NULL REFERENCES proveedores(id) ON DELETE CASCADE,
    tipo_retencion_id integer NOT NULL REFERENCES tipos_retencion(id),
    PRIMARY KEY (proveedor_id, tipo_retencion_id)
)
"""


def _identificacion_unica() -> str:
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


def _ejecutar(db, sql: str, parametros: dict | None = None) -> None:
    db.run(db.conexion.execute(text(sql), parametros or {}))


@dataclass
class Base:
    proveedor_id: int
    proveedor_b_id: int
    producto_id: int
    renta_id: int
    iva_id: int
    retencion_b_id: int


@pytest.fixture
def base(db, tenants) -> Base:
    _ejecutar(db, DDL_PROVEEDOR_TIPOS_RETENCION)
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    eb, pb = tenants.b.empresa_id, tenants.b.punto_emision_id
    sufijo = uuid.uuid4().hex[:8].upper()

    proveedor = db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, direccion, activo) "
        "VALUES (:e, :p, :i, 'ACME S.A.', 'AV. AMAZONAS Y NAPO', true) RETURNING id",
        {"e": e, "p": p, "i": _identificacion_unica()},
    )
    proveedor_b = db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, activo) "
        "VALUES (:e, :p, :i, 'AJENO S.A.', true) RETURNING id",
        {"e": eb, "p": pb, "i": _identificacion_unica()},
    )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre) VALUES (:e, :p, :n) RETURNING id",
        {"e": e, "p": p, "n": f"CAT {sufijo}"},
    )
    producto = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO UNO', :cat, 10, '15', true, false) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"P{sufijo}", "cat": categoria},
    )
    renta = db.fila(
        "INSERT INTO tipos_retencion (empresa_id, punto_emision_id, tipo, codigo_sri, porcentaje, nombre, activo) "
        "VALUES (:e, :p, 'RENTA', '303', 1, 'HONORARIOS PRUEBA', true) RETURNING id",
        {"e": e, "p": p},
    )
    iva = db.fila(
        "INSERT INTO tipos_retencion (empresa_id, punto_emision_id, tipo, codigo_sri, porcentaje, nombre, activo) "
        "VALUES (:e, :p, 'IVA', '9', 30, 'IVA PRUEBA', true) RETURNING id",
        {"e": e, "p": p},
    )
    retencion_b = db.fila(
        "INSERT INTO tipos_retencion (empresa_id, punto_emision_id, tipo, codigo_sri, porcentaje, nombre, activo) "
        "VALUES (:e, :p, 'RENTA', '304', 2, 'AJENA PRUEBA', true) RETURNING id",
        {"e": eb, "p": pb},
    )
    for retencion_id in (renta, iva):
        _ejecutar(
            db,
            "INSERT INTO proveedor_tipos_retencion (proveedor_id, tipo_retencion_id) VALUES (:p, :r)",
            {"p": proveedor, "r": retencion_id},
        )
    return Base(proveedor, proveedor_b, producto, renta, iva, retencion_b)


def _agente(db, tenants, valor: bool) -> None:
    _ejecutar(
        db,
        "UPDATE empresas SET es_agente_retencion = :v WHERE id = :e",
        {"v": valor, "e": tenants.a.empresa_id},
    )


def _linea(producto_id: int, cantidad: str = "1", precio: str = "100.00", tipo: str = "15") -> dict:
    return {
        "producto_id": producto_id,
        "descripcion": "prod",
        "cantidad": cantidad,
        "precio_unitario": precio,
        "descuento_porcentaje": "0",
        "tipo_impuesto": tipo,
    }


def _cuerpo(base: Base, numero: str = "1-2-45", **extra) -> dict:
    cuerpo = {
        "numero_documento": numero,
        "proveedor_id": base.proveedor_id,
        "fecha_emision": "2026-12-01",
        "items": [_linea(base.producto_id)],
    }
    cuerpo.update(extra)
    return cuerpo


def _procesar(cliente, compra_id: int, **extra):
    cuerpo = {"numero_autorizacion": AUTORIZACION, "fecha_autorizacion_sri": "2026-12-02T10:00:00", **extra}
    return cliente.post(f"/compras/{compra_id}/procesar", json=cuerpo)


# ---------- GET /compras/catalogos/defaults ----------


def test_defaults_con_agente_trae_direccion_y_retenciones_del_proveedor(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.get("/compras/catalogos/defaults", params={"proveedor_id": base.proveedor_id})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["es_agente_retencion"] is True
    assert cuerpo["direccion"] == "AV. AMAZONAS Y NAPO"
    assert [t["id"] for t in cuerpo["tipos_retencion"]] == [base.renta_id, base.iva_id]
    renta = cuerpo["tipos_retencion"][0]
    assert renta == {"id": base.renta_id, "tipo": "RENTA", "codigo_sri": "303", "porcentaje": "1.00",
                     "nombre": "HONORARIOS PRUEBA"}


def test_defaults_sin_agente_devuelve_lista_vacia(cliente, base, db, tenants):
    _agente(db, tenants, False)
    r = cliente.get("/compras/catalogos/defaults", params={"proveedor_id": base.proveedor_id})
    assert r.status_code == 200, r.text
    assert r.json()["es_agente_retencion"] is False
    assert r.json()["tipos_retencion"] == []
    assert r.json()["direccion"] == "AV. AMAZONAS Y NAPO"


def test_defaults_de_proveedor_ajeno_o_inexistente_da_404(cliente, base, db, tenants):
    _agente(db, tenants, True)
    assert cliente.get("/compras/catalogos/defaults", params={"proveedor_id": base.proveedor_b_id}).status_code == 404
    assert cliente.get("/compras/catalogos/defaults", params={"proveedor_id": 999999999}).status_code == 404


def test_defaults_sin_token_da_401(cliente, base):
    assert cliente.sin_token().get("/compras/catalogos/defaults", params={"proveedor_id": base.proveedor_id}).status_code == 401


def test_defaults_exige_proveedor_id(cliente, base):
    assert cliente.get("/compras/catalogos/defaults").status_code == 422


# ---------- reglas de agente de retención ----------


def test_crear_con_retenciones_sin_agente_da_400_y_no_crea(cliente, base, db, tenants):
    _agente(db, tenants, False)
    r = cliente.post("/compras/", json=_cuerpo(base, retenciones_ids=[base.renta_id]))
    assert r.status_code == 400
    assert "NO ES AGENTE" in r.json()["detail"]
    assert db.fila("SELECT count(*) FROM compras WHERE proveedor_id = :p", {"p": base.proveedor_id}) == 0


def test_crear_con_retencion_de_otra_empresa_da_400(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.post("/compras/", json=_cuerpo(base, retenciones_ids=[base.retencion_b_id]))
    assert r.status_code == 400


def test_crear_con_retenciones_repetidas_da_400(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.post("/compras/", json=_cuerpo(base, retenciones_ids=[base.renta_id, base.renta_id]))
    assert r.status_code == 400


def test_mas_de_20_retenciones_da_422(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.post("/compras/", json=_cuerpo(base, retenciones_ids=list(range(1, 22))))
    assert r.status_code == 422


def test_vista_previa_sin_agente_con_retenciones_da_400(cliente, base, db, tenants):
    _agente(db, tenants, False)
    r = cliente.post("/compras/vista-previa", json=_cuerpo(base, retenciones_ids=[base.renta_id]))
    assert r.status_code == 400


def test_procesar_sin_agente_con_retenciones_da_400(cliente, base, db, tenants):
    _agente(db, tenants, False)
    compra = cliente.post("/compras/", json=_cuerpo(base)).json()
    r = _procesar(cliente, compra["id"], retenciones_ids=[base.renta_id])
    assert r.status_code == 400
    assert cliente.get(f"/compras/{compra['id']}").json()["estado"] == "BORRADOR"


def test_detalles_sin_agente_con_retenciones_da_400(cliente, base, db, tenants):
    _agente(db, tenants, False)
    compra = cliente.post("/compras/", json=_cuerpo(base)).json()
    assert _procesar(cliente, compra["id"]).status_code == 200
    r = cliente.patch(f"/compras/{compra['id']}/detalles", json={"retenciones_ids": [base.renta_id]})
    assert r.status_code == 400


# ---------- cálculo en backend (regla 9) ----------


def test_renta_e_iva_se_calculan_en_backend(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.post("/compras/", json=_cuerpo(base, retenciones_ids=[base.renta_id, base.iva_id]))
    assert r.status_code == 201, r.text
    por_tipo = {t["tipo"]: t for t in r.json()["retenciones"]}
    assert por_tipo["RENTA"]["base_imponible"] == "100.00"
    assert por_tipo["RENTA"]["porcentaje"] == "1.00"
    assert por_tipo["RENTA"]["valor_retenido"] == "1.00"
    assert por_tipo["IVA"]["base_imponible"] == "15.00"
    assert por_tipo["IVA"]["porcentaje"] == "30.00"
    assert por_tipo["IVA"]["valor_retenido"] == "4.50"


def test_vista_previa_con_agente_calcula_retenciones(cliente, base, db, tenants):
    _agente(db, tenants, True)
    r = cliente.post("/compras/vista-previa", json=_cuerpo(base, retenciones_ids=[base.iva_id]))
    assert r.status_code == 200, r.text
    assert r.json()["retenciones"][0]["base_imponible"] == "15.00"
    assert r.json()["retenciones"][0]["valor_retenido"] == "4.50"
