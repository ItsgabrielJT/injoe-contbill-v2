"""Notas de crédito de proveedor: valorada y devolución sobre una compra procesada.

Cubre: rebaja de saldo CxP, salida y reverso de stock, límites de saldo y cantidad, bloqueo de la compra con
notas vigentes, reasignación con historial, aislamiento por tenant y filtros.
Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente`.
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
    credito_2_id: int
    sufijo: str


@pytest.fixture
def datos(db, tenants) -> Datos:
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    sufijo = uuid.uuid4().hex[:8].upper()
    proveedor = db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, activo) "
        "VALUES (:e, :p, :i, :n, true) RETURNING id",
        {"e": e, "p": p, "i": _identificacion_unica(), "n": f"PROVEEDOR NCP {sufijo}"},
    )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre) VALUES (:e, :p, :n) RETURNING id",
        {"e": e, "p": p, "n": f"CAT NCP {sufijo}"},
    )
    producto = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO NCP', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"K{sufijo}", "cat": categoria},
    )
    bodega = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, true) RETURNING id",
        {"e": e, "p": p, "n": f"BODEGA NCP {sufijo}"},
    )
    credito_2 = db.fila(
        "SELECT id FROM tipos_credito WHERE empresa_id = :e AND punto_emision_id = :p AND cuotas = 2 AND activo "
        "ORDER BY id LIMIT 1",
        {"e": e, "p": p},
    )
    return Datos(proveedor, producto, bodega, credito_2, sufijo)


def _compra_cuerpo(datos: Datos, numero: str, cantidad: str = "3", **extra) -> dict:
    base = {
        "numero_documento": numero,
        "proveedor_id": datos.proveedor_id,
        "fecha_emision": "2026-12-01",
        "items": [{
            "producto_id": datos.producto_id,
            "bodega_id": datos.bodega_id,
            "descripcion": "prod",
            "cantidad": cantidad,
            "precio_unitario": "10.00",
            "descuento_porcentaje": "0",
            "tipo_impuesto": "15",
        }],
    }
    base.update(extra)
    return base


def _compra_procesada(cliente, datos: Datos, numero: str = "1-2-60", ingresar: bool = True, **extra) -> dict:
    """Compra con 3 unidades a 10 + 15%: total 34.50. Opcionalmente ingresa el stock."""
    creada = cliente.post("/compras/", json=_compra_cuerpo(datos, numero, **extra))
    assert creada.status_code == 201, creada.text
    compra = creada.json()
    r = cliente.post(
        f"/compras/{compra['id']}/procesar",
        json={"numero_autorizacion": AUTORIZACION, "fecha_autorizacion_sri": "2026-12-02T10:00:00"},
    )
    assert r.status_code == 200, r.text
    compra = r.json()
    if ingresar:
        s = cliente.post(
            f"/compras/{compra['id']}/ingresar-stock",
            json={"lineas": [{"item_id": compra["items"][0]["id"], "bodega_id": datos.bodega_id}]},
        )
        assert s.status_code == 200, s.text
        compra = s.json()
    return compra


def _nc_cuerpo(compra: dict, numero: str, tipo: str, cantidad: str = "1", **extra) -> dict:
    base = {
        "numero": numero,
        "compra_id": compra["id"],
        "fecha_emision": "2026-12-05",
        "tipo": tipo,
        "motivo_codigo": "01",
        "motivo": "DEVOLUCIÓN PARCIAL",
        "items": [{"compra_item_id": compra["items"][0]["id"], "cantidad": cantidad}],
    }
    base.update(extra)
    return base


def _saldo_cuotas(compra_detalle: dict) -> list[Decimal]:
    return [Decimal(c["saldo"]) for c in compra_detalle["cuotas"]]


def _existencia(db, producto_id: int, bodega_id: int) -> Decimal:
    fila = db.filas(
        "SELECT cantidad FROM existencias WHERE producto_id = :p AND bodega_id = :b",
        {"p": producto_id, "b": bodega_id},
    )
    return Decimal(str(fila[0][0])) if fila else Decimal("0")


def _crear_procesar_nc(cliente, compra: dict, numero: str, tipo: str, cantidad: str = "1") -> dict:
    creada = cliente.post("/notas-credito-proveedor/", json=_nc_cuerpo(compra, numero, tipo, cantidad))
    assert creada.status_code == 201, creada.text
    r = cliente.post(f"/notas-credito-proveedor/{creada.json()['id']}/procesar")
    assert r.status_code == 200, r.text
    return r.json()


# ---------- valorada ----------


def test_valorada_reduce_saldo_cxp_y_aparece_en_pagos_aplicados(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-61")
    assert _saldo_cuotas(compra) == [Decimal("34.50")]

    nc = _crear_procesar_nc(cliente, compra, "1-2-61", "VALORADA", cantidad="1")
    assert nc["estado"] == "PROCESADA"
    assert nc["totales"]["total"] == "11.50"
    assert nc["cuotas"][0]["monto"] == "11.50"
    assert nc["movimientos"] == []  # valorada no mueve stock

    detalle_compra = cliente.get(f"/compras/{compra['id']}").json()
    assert _saldo_cuotas(detalle_compra) == [Decimal("23.00")]
    assert detalle_compra["banderas"]["puede_anular"] is False
    # CxP cuenta la nota como abono y la muestra en PAGOS APLICADOS del documento.
    documento = cliente.get(f"/cuentas-por-pagar/documentos/COM/{compra['id']}").json()
    pagos = documento["pagos_aplicados"]
    assert pagos and pagos[0]["tipo"] == "NOTA_CREDITO"
    assert pagos[0]["referencia"] == f"N/C {nc['numero']}"
    assert pagos[0]["monto"] == "11.50"


def test_no_se_puede_procesar_dos_veces(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-62", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-62", "VALORADA")
    r = cliente.post(f"/notas-credito-proveedor/{nc['id']}/procesar")
    assert r.status_code == 409, r.text


def test_nc_no_excede_saldo_pendiente(cliente, datos, db):
    compra = _compra_procesada(cliente, datos, "1-2-63", ingresar=False)
    creada = cliente.post("/notas-credito-proveedor/", json=_nc_cuerpo(compra, "1-2-63", "VALORADA", cantidad="3"))
    assert creada.status_code == 201, creada.text
    assert creada.json()["totales"]["total"] == "34.50"
    # Un pago de 30.00 deja 4.50 de saldo: la nota de 34.50 ya no cabe.
    db.fila(
        "UPDATE cuentas_por_pagar SET saldo = saldo - 30 WHERE compra_id = :c RETURNING id",
        {"c": compra["id"]},
    )
    r = cliente.post(f"/notas-credito-proveedor/{creada.json()['id']}/procesar")
    assert r.status_code == 409, r.text
    assert "SALDO PENDIENTE" in r.json()["detail"]


def test_devolucion_no_excede_cantidad_comprada_ni_lo_ya_devuelto(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-65")
    r = cliente.post("/notas-credito-proveedor/", json=_nc_cuerpo(compra, "1-2-65", "DEVOLUCION", cantidad="4"))
    assert r.status_code == 400, r.text
    assert "SUPERA" in r.json()["detail"]

    _crear_procesar_nc(cliente, compra, "1-2-66", "DEVOLUCION", cantidad="2")
    r = cliente.post("/notas-credito-proveedor/", json=_nc_cuerpo(compra, "1-2-67", "DEVOLUCION", cantidad="2"))
    assert r.status_code == 400, r.text


# ---------- devolución: stock ----------


def test_devolucion_hace_salida_y_al_anular_reversa(cliente, datos, db):
    compra = _compra_procesada(cliente, datos, "1-2-68")
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("3")

    nc = _crear_procesar_nc(cliente, compra, "1-2-68", "DEVOLUCION", cantidad="1")
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("2")
    salidas = [m for m in nc["movimientos"] if m["tipo"] == "SALIDA"]
    assert salidas and "SALIDA POR DEVOLUCIÓN N/C" in salidas[0]["descripcion"]
    assert nc["inventario_egresado_en"] is not None

    r = cliente.post(f"/notas-credito-proveedor/{nc['id']}/anular", json={"motivo": "error en cantidades"})
    assert r.status_code == 200, r.text
    anulada = r.json()
    assert anulada["estado"] == "ANULADA"
    assert _existencia(db, datos.producto_id, datos.bodega_id) == Decimal("3")
    reversos = [m for m in anulada["movimientos"] if m["es_reverso"]]
    assert reversos and reversos[0]["tipo"] == "INGRESO"
    # Al anular, el saldo CxP vuelve a su valor original.
    assert _saldo_cuotas(cliente.get(f"/compras/{compra['id']}").json()) == [Decimal("34.50")]


# ---------- compra con notas vigentes ----------


def test_compra_con_nota_de_credito_no_se_anula(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-69", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-69", "VALORADA")
    r = cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "PRUEBA"})
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == "LA COMPRA TIENE PAGOS O NOTAS DE CRÉDITO VIGENTES"
    assert cliente.get(f"/notas-credito-proveedor/{nc['id']}").json()["estado"] == "PROCESADA"


def test_anular_nc_libera_la_compra_para_anularse(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-70", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-70", "VALORADA")
    assert cliente.post(f"/notas-credito-proveedor/{nc['id']}/anular", json={"motivo": "ERROR"}).status_code == 200
    r = cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "PRUEBA"})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "ANULADA"


# ---------- reasignación con historial ----------


def test_reasignar_entre_cuotas_guarda_historial(cliente, datos, db):
    compra = _compra_procesada(cliente, datos, "1-2-71", ingresar=False, tipo_credito_id=datos.credito_2_id)
    assert len(compra["cuotas"]) == 2
    cuota1, cuota2 = compra["cuotas"][0]["id"], compra["cuotas"][1]["id"]

    nc = _crear_procesar_nc(cliente, compra, "1-2-71", "VALORADA")
    total = Decimal(nc["totales"]["total"])
    antes = _saldo_cuotas(cliente.get(f"/compras/{compra['id']}").json())
    assert antes[0] < Decimal(compra["cuotas"][0]["monto"])  # la primera cuota vence antes y absorbe la nota

    r = cliente.post(
        f"/notas-credito-proveedor/{nc['id']}/reasignar",
        json={"asignaciones": [{"cuota_id": cuota2, "monto": str(total)}]},
    )
    assert r.status_code == 200, r.text
    reasignaciones = r.json()["reasignaciones"]
    assert len(reasignaciones) == 1
    assert reasignaciones[0]["total_antes"] == reasignaciones[0]["total_despues"] == str(total)
    assert reasignaciones[0]["antes"] and reasignaciones[0]["despues"]
    despues = cliente.get(f"/compras/{compra['id']}").json()
    assert _saldo_cuotas(despues)[0] == Decimal(compra["cuotas"][0]["monto"])
    assert _saldo_cuotas(despues)[1] < Decimal(compra["cuotas"][1]["monto"])


def test_reasignar_suma_distinta_al_total_da_400(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-72", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-72", "VALORADA")
    cuota = compra["cuotas"][0]["id"]
    r = cliente.post(
        f"/notas-credito-proveedor/{nc['id']}/reasignar",
        json={"asignaciones": [{"cuota_id": cuota, "monto": "1.00"}]},
    )
    assert r.status_code == 400, r.text


# ---------- borrador, listado y aislamiento ----------


def test_listado_totales_aplicado_y_por_aplicar(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-73", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-73", "VALORADA")
    listado = cliente.get("/notas-credito-proveedor/", params={"search": nc["numero"]})
    assert listado.status_code == 200, listado.text
    fila = listado.json()["data"][0]
    assert fila["aplicado"] == "11.50"
    assert fila["por_aplicar"] == "0.00"
    assert fila["compra_numero"] == "001-002-000000073"
    assert listado.json()["totales"]["aplicado"] == "11.50"


def test_filtro_avanzado_no_permitido_da_400(cliente):
    filtro = json.dumps([{"field": "no_existe", "op": "eq", "value": "x"}])
    r = cliente.get("/notas-credito-proveedor/", params={"filters": filtro})
    assert r.status_code == 400, r.text


def test_nc_aislada_por_tenant(cliente, datos, tenants):
    compra = _compra_procesada(cliente, datos, "1-2-74", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-74", "VALORADA")
    assert cliente.con(tenants.b).get(f"/notas-credito-proveedor/{nc['id']}").status_code == 404
    otro = cliente.con(tenants.b).get("/notas-credito-proveedor/", params={"search": nc["numero"]})
    assert otro.status_code == 200 and otro.json()["total"] == 0


def test_pdf_exportacion_y_auditoria(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-75", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-75", "VALORADA")
    pdf = cliente.get(f"/notas-credito-proveedor/{nc['id']}/pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf")
    xlsx = cliente.get("/notas-credito-proveedor/exportar", params={"formato": "xlsx", "search": nc["numero"]})
    assert xlsx.status_code == 200
    assert cliente.get("/notas-credito-proveedor/auditoria", params={"search": nc["numero"]}).json()["total"] >= 1


def test_compra_con_nc_se_bloquea_aunque_cxp_no_vea_abonos(cliente, datos, monkeypatch):
    """El chequeo explícito contra notas de crédito de proveedor bloquea la anulación por sí solo."""
    from app.modules.compras.infrastructure.persistence import cuentas_por_pagar_adapter as cxp_adapter

    compra = _compra_procesada(cliente, datos, "1-2-76", ingresar=False)
    nc = _crear_procesar_nc(cliente, compra, "1-2-76", "VALORADA")

    async def sin_abonos(self, tenant, documento_id):
        return False

    monkeypatch.setattr(cxp_adapter.AdaptadorCuentasPorPagar, "tiene_abonos", sin_abonos)
    r = cliente.post(f"/compras/{compra['id']}/anular", json={"motivo": "PRUEBA"})
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == "LA COMPRA TIENE PAGOS O NOTAS DE CRÉDITO VIGENTES"
    assert cliente.get(f"/notas-credito-proveedor/{nc['id']}").json()["estado"] == "PROCESADA"


def test_detalle_compra_expone_cantidad_devuelta_por_item(cliente, datos):
    compra = _compra_procesada(cliente, datos, "1-2-77")
    assert cliente.get(f"/compras/{compra['id']}").json()["items"][0]["cantidad_devuelta"] == "0.00"

    _crear_procesar_nc(cliente, compra, "1-2-77", "DEVOLUCION", cantidad="1")

    items = cliente.get(f"/compras/{compra['id']}").json()["items"]
    assert Decimal(items[0]["cantidad_devuelta"]) == Decimal("1")
