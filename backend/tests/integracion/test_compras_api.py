"""Compras: borrador, retenciones guardadas, procesar (CxP real), listado, ingreso de stock, anulación, documentos.

Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente`.
"""

import json
from decimal import Decimal
import uuid
from dataclasses import dataclass

import pytest

from app.modules.compras.infrastructure.persistence.repositories import SqlAlchemyCompraRepository

pytestmark = pytest.mark.integracion

AUTORIZACION = "1" * 49


def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


@dataclass
class Datos:
    proveedor_id: int
    producto_id: int
    producto2_id: int
    servicio_id: int
    bodega_id: int
    bodega2_id: int
    credito_3_id: int
    retencion_iva_id: int


@pytest.fixture
def datos(db, tenants) -> Datos:
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    sufijo = uuid.uuid4().hex[:8].upper()
    proveedor = db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, activo) "
        "VALUES (:e, :p, :i, 'ACME S.A.', true) RETURNING id",
        {"e": e, "p": p, "i": _identificacion_unica()},
    )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre) VALUES (:e, :p, :n) RETURNING id",
        {"e": e, "p": p, "n": f"CAT {sufijo}"},
    )
    producto = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO UNO', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"P{sufijo}", "cat": categoria},
    )
    producto2 = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO DOS', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"Q{sufijo}", "cat": categoria},
    )
    servicio = db.fila(
        "INSERT INTO servicios (empresa_id, punto_emision_id, codigo, nombre, precio_venta, tipo_impuesto, activo) "
        "VALUES (:e, :p, :c, 'SERVICIO UNO', 5, '0', true) RETURNING id",
        {"e": e, "p": p, "c": f"S{sufijo}"},
    )
    bodega = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, 'BODEGA CENTRAL', true) "
        "RETURNING id",
        {"e": e, "p": p},
    )
    bodega2 = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, 'BODEGA NORTE', true) "
        "RETURNING id",
        {"e": e, "p": p},
    )
    credito_3 = db.fila(
        "SELECT id FROM tipos_credito WHERE empresa_id = :e AND punto_emision_id = :p AND cuotas = 3 AND activo "
        "ORDER BY id LIMIT 1",
        {"e": e, "p": p},
    )
    retencion_iva = db.fila(
        "SELECT id FROM tipos_retencion WHERE empresa_id = :e AND punto_emision_id = :p AND tipo = 'IVA' "
        "AND porcentaje = 30 AND activo ORDER BY id LIMIT 1",
        {"e": e, "p": p},
    )
    return Datos(proveedor, producto, producto2, servicio, bodega, bodega2, credito_3, retencion_iva)


def _linea(producto_id: int, cantidad: str = "2", precio: str = "10.00", tipo: str = "15") -> dict:
    return {
        "producto_id": producto_id,
        "descripcion": "prod",
        "cantidad": cantidad,
        "precio_unitario": precio,
        "descuento_porcentaje": "0",
        "tipo_impuesto": tipo,
    }


def _cuerpo(datos: Datos, numero: str = "1-2-45", **extra) -> dict:
    base = {
        "numero_documento": numero,
        "proveedor_id": datos.proveedor_id,
        "fecha_emision": "2026-12-01",
        "items": [_linea(datos.producto_id)],
    }
    base.update(extra)
    return base


def _procesar(cliente, compra_id: int, **extra):
    cuerpo = {"numero_autorizacion": AUTORIZACION, "fecha_autorizacion_sri": "2026-12-02T10:00:00", **extra}
    return cliente.post(f"/compras/{compra_id}/procesar", json=cuerpo)


def _existencia(db, producto_id: int, bodega_id: int):
    fila = db.filas(
        "SELECT cantidad FROM existencias WHERE producto_id = :p AND bodega_id = :b", {"p": producto_id, "b": bodega_id}
    )
    return str(fila[0][0]) if fila else None


# ---------- borrador ----------


def test_crear_normaliza_numero_mayusculas_y_recalcula_totales(cliente, datos):
    r = cliente.post("/compras/", json=_cuerpo(datos, total="999.00", subtotal_15="1"))
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    assert cuerpo["numero_documento"] == "001-002-000000045"
    assert cuerpo["estado"] == "BORRADOR"
    assert cuerpo["totales"]["subtotal"] == "20.00"
    assert cuerpo["totales"]["iva"] == "3.00"
    assert cuerpo["totales"]["total"] == "23.00"
    assert cuerpo["items"][0]["descripcion"] == "PROD"
    assert cuerpo["banderas"]["puede_editar"] is True
    assert cuerpo["banderas"]["puede_anular"] is False


def test_numero_duplicado_del_mismo_proveedor_da_409(cliente, datos):
    assert cliente.post("/compras/", json=_cuerpo(datos)).status_code == 201
    assert cliente.post("/compras/", json=_cuerpo(datos)).status_code == 409


def test_carrera_de_numero_duplicado_la_resuelve_el_indice_unico(cliente, datos, monkeypatch):
    """Simula que dos altas pasan la verificación previa: el índice único responde con 409 y no con 500."""
    assert cliente.post("/compras/", json=_cuerpo(datos)).status_code == 201

    async def sin_conflicto(self, tenant, proveedor_id, numero, excluir_id):
        return False

    monkeypatch.setattr(SqlAlchemyCompraRepository, "numero_ocupado", sin_conflicto)
    r = cliente.post("/compras/", json=_cuerpo(datos))
    assert r.status_code == 409, r.text
    assert "NÚMERO" in r.json()["detail"] or "NUMERO" in r.json()["detail"].upper()


def test_fecha_emision_futura_y_numero_invalido_dan_400(cliente, datos):
    assert cliente.post("/compras/", json=_cuerpo(datos, fecha_emision="2099-01-01")).status_code == 400
    assert cliente.post("/compras/", json=_cuerpo(datos, numero="ABC")).status_code == 400


def test_autorizacion_invalida_no_se_guarda(cliente, datos):
    r = cliente.post("/compras/", json=_cuerpo(datos, numero="1-2-46", numero_autorizacion="123"))
    assert r.status_code == 400


def test_aislamiento_de_tenant(cliente, datos, tenants):
    compra_id = cliente.post("/compras/", json=_cuerpo(datos)).json()["id"]
    ajeno = cliente.con(tenants.b)
    assert ajeno.get(f"/compras/{compra_id}").status_code == 404
    assert ajeno.put(f"/compras/{compra_id}", json=_cuerpo(datos)).status_code == 404
    assert ajeno.delete(f"/compras/{compra_id}").status_code == 404
    assert ajeno.post(f"/compras/{compra_id}/procesar", json={}).status_code == 404


def test_vista_previa_coincide_con_lo_guardado(cliente, datos):
    cuerpo = _cuerpo(datos, tipo_credito_id=datos.credito_3_id, fecha_emision="2026-12-01")
    vista = cliente.post("/compras/vista-previa", json=cuerpo)
    assert vista.status_code == 200, vista.text
    previa = vista.json()
    assert [c["monto"] for c in previa["cronograma"]] == ["7.67", "7.67", "7.66"]
    assert previa["totales"]["total"] == "23.00"
    guardada = cliente.post("/compras/", json=cuerpo).json()
    assert guardada["totales"] == previa["totales"]


def test_borrador_se_edita_y_se_elimina_logicamente(cliente, datos):
    compra = cliente.post("/compras/", json=_cuerpo(datos)).json()
    r = cliente.put(f"/compras/{compra['id']}", json=_cuerpo(datos, numero="1-2-45", notas="ajustada"))
    assert r.status_code == 200 and r.json()["notas"] == "AJUSTADA"
    assert cliente.delete(f"/compras/{compra['id']}").status_code == 204
    assert cliente.get(f"/compras/{compra['id']}").status_code == 404


# ---------- retenciones ----------


def test_retenciones_del_borrador_se_guardan_y_procesar_usa_las_guardadas(cliente, datos, db, tenants):
    db.fila("UPDATE empresas SET es_agente_retencion = true WHERE id = :e RETURNING id", {"e": tenants.a.empresa_id})
    compra = cliente.post("/compras/", json=_cuerpo(datos, retenciones_ids=[datos.retencion_iva_id])).json()
    assert compra["retenciones"][0]["valor_retenido"] == "0.90"
    r = _procesar(cliente, compra["id"])
    assert r.status_code == 200, r.text
    assert r.json()["retenciones"][0]["valor_retenido"] == "0.90"

    # La retención se resta del saldo por pagar: la cuota la guarda y SALDO = TOTAL - PAGADO - RETENCIÓN.
    cuota = r.json()["cuotas"][0]
    assert cuota["retencion"] == "0.90"
    assert Decimal(cuota["saldo"]) == Decimal(cuota["monto"]) - Decimal("0.90")
    lista = cliente.get("/compras/", params={"proveedor_id": datos.proveedor_id}).json()
    fila = next(f for f in lista["data"] if f["id"] == compra["id"])
    assert fila["retencion"] == "0.90"
    assert Decimal(fila["saldo"]) == Decimal(fila["total"]) - Decimal(fila["pagado"]) - Decimal(fila["retencion"])


def test_retencion_con_empresa_no_agente_da_400(cliente, datos):
    r = cliente.post("/compras/", json=_cuerpo(datos, retenciones_ids=[datos.retencion_iva_id]))
    assert r.status_code == 400
    assert "NO ES AGENTE" in r.json()["detail"]


def test_editar_borrador_recalcula_retenciones(cliente, datos, db, tenants):
    db.fila("UPDATE empresas SET es_agente_retencion = true WHERE id = :e RETURNING id", {"e": tenants.a.empresa_id})
    compra = cliente.post("/compras/", json=_cuerpo(datos, retenciones_ids=[datos.retencion_iva_id])).json()
    r = cliente.put(f"/compras/{compra['id']}", json=_cuerpo(datos, retenciones_ids=[]))
    assert r.status_code == 200 and r.json()["retenciones"] == []


# ---------- procesar ----------


def test_procesar_crea_cuotas_reales_y_actualiza_precio_compra(cliente, datos, db):
    compra = cliente.post("/compras/", json=_cuerpo(datos, tipo_credito_id=datos.credito_3_id)).json()
    r = _procesar(cliente, compra["id"])
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "PROCESADA"
    cuotas = db.filas(
        "SELECT numero_cuota, monto, saldo, estado FROM cuentas_por_pagar WHERE compra_id = :c ORDER BY numero_cuota",
        {"c": compra["id"]},
    )
    assert [str(c[1]) for c in cuotas] == ["7.67", "7.67", "7.66"]
    assert all(c[3] == "PENDIENTE" for c in cuotas)
    precio = db.fila(
        "SELECT precio_compra FROM productos_proveedores WHERE producto_id = :p AND proveedor_id = :v",
        {"p": datos.producto_id, "v": datos.proveedor_id},
    )
    assert str(precio) == "10.00"


def test_procesar_sin_autorizacion_o_editar_procesada_falla(cliente, datos):
    compra = cliente.post("/compras/", json=_cuerpo(datos)).json()
    assert cliente.post(f"/compras/{compra['id']}/procesar", json={"fecha_autorizacion_sri": "2026-12-02T10:00:00"}).status_code == 400
    _procesar(cliente, compra["id"])
    assert cliente.put(f"/compras/{compra['id']}", json=_cuerpo(datos)).status_code == 409
    assert cliente.delete(f"/compras/{compra['id']}").status_code == 409


def test_detalle_de_procesada_trae_cuotas_y_banderas(cliente, datos):
    compra = cliente.post("/compras/", json=_cuerpo(datos, tipo_credito_id=datos.credito_3_id)).json()
    _procesar(cliente, compra["id"])
    detalle = cliente.get(f"/compras/{compra['id']}").json()
    assert len(detalle["cuotas"]) == 3
    assert detalle["tipo_credito"]["nombre"] == "3 MESES"
    assert detalle["banderas"] == {
        "puede_editar": False,
        "puede_procesar": False,
        "puede_ingresar_stock": True,
        "puede_anular": True,
        "puede_eliminar": False,
    }
    assert detalle["pagos_aplicados"] == []
    assert detalle["anulacion"] is None


# ---------- listado y filtros ----------


def test_listado_totales_y_filtro_avanzado(cliente, datos):
    a = cliente.post("/compras/", json=_cuerpo(datos, numero="1-2-100")).json()
    cliente.post("/compras/", json=_cuerpo(datos, numero="1-2-101"))
    _procesar(cliente, a["id"])

    r = cliente.get("/compras/", params={"proveedor_id": datos.proveedor_id})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["total"] == 2
    assert cuerpo["totales"]["total"] == "46.00"
    assert cuerpo["totales"]["saldo"] == "23.00"
    fila = next(f for f in cuerpo["data"] if f["id"] == a["id"])
    assert fila["estado"] == "PROCESADA" and fila["porcentaje"] == "15%"
    assert fila["tipo_compra_codigo"] is None

    r = cliente.get("/compras/", params={"estado": "PROCESADA", "proveedor_id": datos.proveedor_id})
    assert r.json()["total"] == 1

    filtro = json.dumps([{"field": "total", "op": "eq", "value": "23.00"}])
    r = cliente.get("/compras/", params={"filters": filtro, "proveedor_id": datos.proveedor_id})
    assert r.status_code == 200 and r.json()["total"] == 2

    invalido = json.dumps([{"field": "campo_inexistente", "op": "eq", "value": "1"}])
    assert cliente.get("/compras/", params={"filters": invalido}).status_code == 400


# ---------- stock ----------


def test_ingresar_stock_en_dos_bodegas_sin_duplicar(cliente, datos, db):
    compra = cliente.post("/compras/", json={
        **_cuerpo(datos, numero="1-2-200"),
        "items": [_linea(datos.producto_id, "2"), _linea(datos.producto_id, "3")],
    }).json()
    _procesar(cliente, compra["id"])
    item_ids = [i["id"] for i in cliente.get(f"/compras/{compra['id']}").json()["items"]]
    lineas = {"lineas": [{"item_id": item_ids[0], "bodega_id": datos.bodega_id},
                         {"item_id": item_ids[1], "bodega_id": datos.bodega2_id}]}

    r = cliente.post(f"/compras/{compra['id']}/ingresar-stock", json=lineas)
    assert r.status_code == 200, r.text
    assert _existencia(db, datos.producto_id, datos.bodega_id) == "2.00"
    assert _existencia(db, datos.producto_id, datos.bodega2_id) == "3.00"
    detalle = r.json()
    assert len(detalle["movimientos"]) == 2
    assert all("COMPRA" in m["descripcion"] for m in detalle["movimientos"])
    assert detalle["banderas"]["puede_ingresar_stock"] is False

    otra = cliente.post(f"/compras/{compra['id']}/ingresar-stock", json=lineas).json()
    assert len(otra["movimientos"]) == 2
    assert _existencia(db, datos.producto_id, datos.bodega_id) == "2.00"


def test_anular_restaura_existencias_y_cancela_cuotas(cliente, datos, db):
    compra = cliente.post("/compras/", json=_cuerpo(datos, tipo_credito_id=datos.credito_3_id)).json()
    _procesar(cliente, compra["id"])
    item_id = cliente.get(f"/compras/{compra['id']}").json()["items"][0]["id"]
    cliente.post(f"/compras/{compra['id']}/ingresar-stock",
                 json={"lineas": [{"item_id": item_id, "bodega_id": datos.bodega_id}]})
    assert _existencia(db, datos.producto_id, datos.bodega_id) == "2.00"

    r = cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "error en cantidades"})
    assert r.status_code == 200, r.text
    detalle = r.json()
    assert detalle["estado"] == "ANULADA"
    assert detalle["anulacion"]["motivo"] == "ERROR EN CANTIDADES"
    assert detalle["anulacion"]["usuario"] == tenants_admin_name(db)
    assert _existencia(db, datos.producto_id, datos.bodega_id) == "0.00"
    assert any(m["es_reverso"] and m["descripcion"].startswith("REVERSO POR ANULACIÓN DE COMPRA")
               for m in detalle["movimientos"])
    estados = db.filas("SELECT DISTINCT estado FROM cuentas_por_pagar WHERE compra_id = :c", {"c": compra["id"]})
    assert estados == [("ANULADA",)]
    assert cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "otra vez"}).status_code == 409


def test_anular_sin_stock_suficiente_no_deja_cambios_parciales(cliente, datos, db):
    compra = cliente.post("/compras/", json=_cuerpo(datos, tipo_credito_id=datos.credito_3_id)).json()
    _procesar(cliente, compra["id"])
    item_id = cliente.get(f"/compras/{compra['id']}").json()["items"][0]["id"]
    cliente.post(f"/compras/{compra['id']}/ingresar-stock",
                 json={"lineas": [{"item_id": item_id, "bodega_id": datos.bodega_id}]})
    db.fila("UPDATE existencias SET cantidad = 1 WHERE producto_id = :p AND bodega_id = :b RETURNING id",
            {"p": datos.producto_id, "b": datos.bodega_id})

    r = cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "prueba"})
    assert r.status_code == 409, r.text
    detalle = cliente.get(f"/compras/{compra['id']}").json()
    assert detalle["estado"] == "PROCESADA"
    assert detalle["anulacion"] is None
    assert {c["estado"] for c in detalle["cuotas"]} == {"PENDIENTE"}
    assert _existencia(db, datos.producto_id, datos.bodega_id) == "1.00"


def test_anular_exige_motivo(cliente, datos):
    compra = cliente.post("/compras/", json=_cuerpo(datos)).json()
    _procesar(cliente, compra["id"])
    assert cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "  "}).status_code == 400


# ---------- documentos, auditoría y catálogo ----------


def test_pdf_de_compra_y_de_retencion(cliente, datos, db, tenants):
    compra = cliente.post("/compras/", json=_cuerpo(datos)).json()
    r = cliente.get(f"/compras/{compra['id']}/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert cliente.get(f"/compras/{compra['id']}/retencion/pdf").status_code == 404

    db.fila("UPDATE empresas SET es_agente_retencion = true WHERE id = :e RETURNING id", {"e": tenants.a.empresa_id})
    con_ret = cliente.post("/compras/", json=_cuerpo(datos, numero="1-2-300", retenciones_ids=[datos.retencion_iva_id])).json()
    r = cliente.get(f"/compras/{con_ret['id']}/retencion/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


def test_excel_del_listado(cliente, datos):
    cliente.post("/compras/", json=_cuerpo(datos))
    r = cliente.get("/compras/exportar", params={"formato": "xlsx", "proveedor_id": datos.proveedor_id})
    assert r.status_code == 200
    assert r.content.startswith(b"PK")
    assert "spreadsheetml" in r.headers["content-type"]


def test_auditoria_muestra_nombres(cliente, datos, db):
    cliente.post("/compras/", json=_cuerpo(datos))
    r = cliente.get("/compras/auditoria")
    assert r.status_code == 200
    assert r.json()["data"][0]["creado_por"] == tenants_admin_name(db)


def test_catalogo_items_muestra_ultimo_precio_del_proveedor(cliente, datos):
    compra = cliente.post("/compras/", json=_cuerpo(datos)).json()
    _procesar(cliente, compra["id"])
    filas = cliente.get("/compras/catalogos/items", params={"search": "PRODUCTO", "proveedor_id": datos.proveedor_id}).json()
    producto = next(f for f in filas if f["id"] == datos.producto_id and f["tipo"] == "PRODUCTO")
    assert producto["precio_compra"] == "10.00"
    assert producto["aplica_inventario"] is True


def tenants_admin_name(db) -> str:
    return db.fila("SELECT nombre_completo FROM usuarios WHERE id = 1")


# ---------- retención por cuota: vista previa, PATCH y cambios ----------


def _agente(db, tenants):
    db.fila("UPDATE empresas SET es_agente_retencion = true WHERE id = :e RETURNING id", {"e": tenants.a.empresa_id})


def test_vista_previa_retencion_por_cuota_coincide_con_cuotas_creadas(cliente, datos, db, tenants):
    _agente(db, tenants)
    cuerpo = _cuerpo(datos, tipo_credito_id=datos.credito_3_id, fecha_emision="2026-12-01",
                     retenciones_ids=[datos.retencion_iva_id])
    previa = cliente.post("/compras/vista-previa", json=cuerpo).json()
    guardada = cliente.post("/compras/", json=cuerpo).json()
    r = _procesar(cliente, guardada["id"])
    assert r.status_code == 200, r.text
    creadas = r.json()["cuotas"]
    assert [c["monto"] for c in previa["cronograma"]] == [c["monto"] for c in creadas]
    assert [(c["retencion"], c["saldo"]) for c in previa["cronograma"]] == [
        (c["retencion"], c["saldo"]) for c in creadas
    ]
    assert previa["cronograma"][0]["retencion"] == "0.90"


def test_cambiar_retenciones_de_procesada_recalcula_cuotas_y_deja_historial(cliente, datos, db, tenants):
    _agente(db, tenants)
    compra = cliente.post("/compras/", json=_cuerpo(datos, retenciones_ids=[datos.retencion_iva_id])).json()
    _procesar(cliente, compra["id"])
    assert db.fila("SELECT retencion FROM cuentas_por_pagar WHERE compra_id = :c", {"c": compra["id"]}) == Decimal("0.90")

    r = cliente.patch(f"/compras/{compra['id']}/detalles", json={"retenciones_ids": []})
    assert r.status_code == 200, r.text
    cuota = r.json()["cuotas"][0]
    assert cuota["retencion"] == "0.00"
    assert Decimal(cuota["saldo"]) == Decimal(cuota["monto"])
    assert db.fila(
        "SELECT count(*) FROM cuentas_por_pagar_cambios WHERE campo = 'retencion' AND documento_id = :c",
        {"c": compra["id"]},
    ) == 1


def test_cambiar_retenciones_con_pagos_aplicados_da_409(cliente, datos, db, tenants):
    _agente(db, tenants)
    compra = cliente.post("/compras/", json=_cuerpo(datos, retenciones_ids=[datos.retencion_iva_id])).json()
    _procesar(cliente, compra["id"])
    db.fila("UPDATE cuentas_por_pagar SET saldo = saldo - 1 WHERE compra_id = :c RETURNING id", {"c": compra["id"]})
    r = cliente.patch(f"/compras/{compra['id']}/detalles", json={"retenciones_ids": []})
    assert r.status_code == 409
    assert r.json()["detail"] == "NO SE PUEDEN CAMBIAR LAS RETENCIONES: LA COMPRA TIENE PAGOS APLICADOS"

