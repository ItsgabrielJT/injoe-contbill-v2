"""Factura autorizada: CxC automática, salida de inventario con origen, anulación con motivo y REINTENTAR.

Contra la base local con transacción revertida. El SRI no se llama: se usa `_autorizar_factura` directamente,
que es el punto donde la factura queda AUTORIZADA.
"""

import uuid
import itertools
from datetime import date
from decimal import Decimal

import pytest

from app.modules.facturacion.application.dto import ContextoTenant as ContextoFactura
from app.modules.facturacion.application.use_cases.gestionar_facturas import (
    CancelarFacturaUseCase,
    ReintentarAutomaticosUseCase,
    _autorizar_factura,
    _generar_cuentas_cobrar,
)
from app.modules.facturacion.domain.exceptions import FacturaNoCancelable
from app.modules.facturacion.infrastructure.automaticos_adapter import CuentasPorCobrarFacturaAdaptador
from app.modules.facturacion.infrastructure.persistence.repositories import SqlAlchemyFacturaRepository
from app.modules.inventario import public as inventario
from app.modules.inventario.application.dto import ContextoTenant as ContextoInventario
from app.modules.inventario.infrastructure.persistence.repositories import (
    SqlAlchemyMovimientoRepository,
    SqlAlchemyProductoRepository,
)
from app.shared.application.trazabilidad import OrigenDocumento

def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores o clientes de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


pytestmark = pytest.mark.integracion

_secuencia = itertools.count(1)
FECHA = date(2026, 1, 10)


def _sesion(db):
    if not hasattr(db, "_sesion_fac"):
        db._sesion_fac = db.sesion()
    return db._sesion_fac


def _ctx(t) -> ContextoFactura:
    return ContextoFactura(empresa_id=t.empresa_id, punto_emision_id=t.punto_emision_id, usuario_id=t.usuario_id)


def _cliente(db, t, correo=False):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO clientes (empresa_id, punto_emision_id, identificacion, tipo_cliente, nombres, razon_social, "
        "direcciones, telefonos, correos, activo, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', 'CLIENTE AUTOMATICO', 'CLIENTE AUTOMATICO', '[]', '[]', '[]', true, now()) "
        "RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id, "i": f"1791{n:09d}"},
    )


def _tipo_credito(db, t, cuotas=3, periodicidad="MENSUAL"):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO tipos_credito (empresa_id, punto_emision_id, nombre, cuotas, periodicidad, aplica_venta, "
        "aplica_compra, activo) VALUES (:e, :p, :n, :c, :per, true, true, true) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id, "n": f"CREDITO {n}", "c": cuotas, "per": periodicidad},
    )


def _producto(db, t, aplica=True):
    n = next(_secuencia)
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, TRUE) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id, "n": f"CAT {n}"},
    )
    return db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, tipo_impuesto, "
        "aplica_inventario, activo) VALUES (:e, :p, :c, :nom, :cat, 10, '15', :aplica, TRUE) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id, "c": f"AUT-{n}", "nom": f"PRODUCTO {n}", "cat": categoria, "aplica": aplica},
    )


def _bodega(db, t):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, TRUE) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id, "n": f"BODEGA {n}"},
    )


def _ingreso(db, t, producto, bodega, cantidad):
    origen = OrigenDocumento(
        tipo="COMPRA", id=next(_secuencia), numero="001-001-000000001", fecha=FECHA,
        tercero_nombre="PROVEEDOR", tercero_identificacion=_identificacion_unica(), usuario_id=t.usuario_id,
        etiqueta_tercero="PROVEEDOR",
    )
    db.run(
        inventario.registrar_movimiento_documento(
            _sesion(db), ContextoInventario(empresa_id=t.empresa_id, punto_emision_id=t.punto_emision_id, usuario_id=t.usuario_id),
            "INGRESO", bodega, [inventario.LineaDocumento(producto_id=producto, cantidad=Decimal(cantidad))], origen,
        )
    )


def _stock(db, producto, bodega):
    return db.fila("SELECT cantidad FROM existencias WHERE producto_id = :p AND bodega_id = :b", {"p": producto, "b": bodega})


def _factura(db, t, cliente_id, total="23.00", estado="BORRADOR", tipo_credito_id=None, con_item=None, fecha_pago=None):
    n = next(_secuencia)
    factura = db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, cliente_id, numero, tipo_receptor, estado, "
        "fecha_emision, fecha_pago, total, tipo_credito_id, creado_en) "
        "VALUES (:e, :p, :u, :c, :num, :tr, :est, :f, :fp, :t, :tc, now()) RETURNING id",
        {
            "e": t.empresa_id, "p": t.punto_emision_id, "u": t.usuario_id, "c": cliente_id,
            "num": f"001-001-{n:09d}", "tr": "cliente" if cliente_id else "consumidor_final", "est": estado,
            "f": FECHA, "fp": fecha_pago, "t": Decimal(total), "tc": tipo_credito_id,
        },
    )
    if con_item is not None:
        producto, bodega = con_item
        db.fila(
            "INSERT INTO facturas_items (factura_id, producto_id, bodega_id, descripcion, codigo, cantidad, "
            "precio_unitario, descuento_porcentaje, aplica_iva, tipo_impuesto, subtotal, iva_amount, ice_amount, "
            "irbpnr_amount, total, creado_en) VALUES (:f, :p, :b, 'ITEM PRUEBA', 'ITM', 2, 10, 0, true, '15', 20, 3, 0, 0, 23, now()) "
            "RETURNING id",
            {"f": factura, "p": producto, "b": bodega},
        )
    return factura


def _autorizar(db, t, factura_id):
    session = _sesion(db)
    repo = SqlAlchemyFacturaRepository(session)
    factura = db.run(repo.obtener(factura_id, t.empresa_id, t.punto_emision_id))
    return db.run(
        _autorizar_factura(
            repo, factura, None, None, None, None, _ctx(t),
            SqlAlchemyProductoRepository(session), SqlAlchemyMovimientoRepository(session),
        )
    )


def _cuotas_sql(db, factura_id):
    return db.filas(
        "SELECT numero_cuota, fecha_vencimiento, monto, estado FROM cuentas_por_cobrar "
        "WHERE factura_id = :f ORDER BY numero_cuota",
        {"f": factura_id},
    )


def test_factura_a_credito_tres_meses_autorizada_genera_tres_cuotas(db, tenants):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=3)
    factura = _factura(db, t, _cliente(db, t), total="300.00", tipo_credito_id=tipo, estado="BORRADOR")
    autorizada = _autorizar(db, t, factura)
    assert autorizada.estado.value == "AUTORIZADA"
    assert autorizada.error_cuentas_cobrar is None
    assert autorizada.cuentas_cobrar_generadas_en is not None
    cuotas = _cuotas_sql(db, factura)
    assert [c[0] for c in cuotas] == [1, 2, 3]
    assert sum(c[2] for c in cuotas) == Decimal("300.00")
    assert [c[1] for c in cuotas] == [date(2026, 1, 10), date(2026, 2, 10), date(2026, 3, 10)]


def test_generar_cuentas_es_idempotente(db, tenants):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=3)
    factura = _factura(db, t, _cliente(db, t), total="300.00", tipo_credito_id=tipo, estado="BORRADOR")
    _autorizar(db, t, factura)
    repo = SqlAlchemyFacturaRepository(_sesion(db))
    factura_obj = db.run(repo.obtener(factura, t.empresa_id, t.punto_emision_id))
    db.run(_generar_cuentas_cobrar(repo, factura_obj, _ctx(t)))
    assert len(_cuotas_sql(db, factura)) == 3


def test_consumidor_final_autoriza_sin_cuentas_por_cobrar(db, tenants):
    t = tenants.b
    factura = _factura(db, t, None, estado="BORRADOR")
    autorizada = _autorizar(db, t, factura)
    assert autorizada.estado.value == "AUTORIZADA"
    assert _cuotas_sql(db, factura) == []
    assert autorizada.error_cuentas_cobrar is None


def test_fallo_de_cxc_no_tumba_la_autorizacion_y_reintentar_lo_resuelve(db, tenants, monkeypatch):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=2)
    factura = _factura(db, t, _cliente(db, t), total="100.00", tipo_credito_id=tipo, estado="BORRADOR")

    def falla(self, *args, **kwargs):
        raise RuntimeError("FALLA SIMULADA DE CXC")

    monkeypatch.setattr(CuentasPorCobrarFacturaAdaptador, "generar", falla)
    autorizada = _autorizar(db, t, factura)
    assert autorizada.estado.value == "AUTORIZADA"
    assert autorizada.error_cuentas_cobrar == "FALLA SIMULADA DE CXC"
    assert _cuotas_sql(db, factura) == []

    monkeypatch.undo()
    session = _sesion(db)
    repo = SqlAlchemyFacturaRepository(session)
    reintentada = db.run(
        ReintentarAutomaticosUseCase(repo, SqlAlchemyProductoRepository(session), SqlAlchemyMovimientoRepository(session))
        .execute(factura, _ctx(t))
    )
    assert reintentada.error_cuentas_cobrar is None
    assert len(_cuotas_sql(db, factura)) == 2


def test_salida_con_origen_y_anulacion_con_motivo_revierte_todo(db, tenants):
    t = tenants.b
    cliente_id = _cliente(db, t)
    bodega = _bodega(db, t)
    producto = _producto(db, t, aplica=True)
    _ingreso(db, t, producto, bodega, 10)
    tipo = _tipo_credito(db, t, cuotas=1)
    factura = _factura(db, t, cliente_id, total="23.00", tipo_credito_id=tipo, con_item=(producto, bodega))
    _autorizar(db, t, factura)
    assert _stock(db, producto, bodega) == Decimal("8.00")

    session = _sesion(db)
    salidas = db.run(inventario.listar_movimientos_documento(session, ContextoInventario(t.empresa_id, t.punto_emision_id, t.usuario_id), "FACTURA", factura))
    assert len(salidas) == 1 and salidas[0].movimiento.tipo.value == "SALIDA"
    assert salidas[0].movimiento.origen_numero is not None
    assert salidas[0].descripcion.startswith("SALIDA POR FACTURA ")
    assert "CLIENTE: CLIENTE AUTOMATICO" in salidas[0].descripcion

    repo = SqlAlchemyFacturaRepository(session)
    cancelada = db.run(
        CancelarFacturaUseCase(repo, SqlAlchemyMovimientoRepository(session)).execute(factura, _ctx(t), "ERROR EN CANTIDADES")
    )
    assert cancelada.estado.value == "CANCELADA"
    assert cancelada.motivo_anulacion == "ERROR EN CANTIDADES"
    assert cancelada.anulado_por == t.usuario_id
    assert _stock(db, producto, bodega) == Decimal("10.00")
    assert all(c[3] == "ANULADA" for c in _cuotas_sql(db, factura))
    reverso = db.filas(
        "SELECT motivo, movimiento_reversado_id FROM movimientos_inventario "
        "WHERE origen_tipo = 'FACTURA' AND origen_id = :f AND movimiento_reversado_id IS NOT NULL",
        {"f": factura},
    )
    assert len(reverso) == 1 and reverso[0][0] == "ERROR EN CANTIDADES"


def test_cancelar_bloqueado_si_hay_cobros_vigentes(db, tenants, monkeypatch):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=1)
    factura = _factura(db, t, _cliente(db, t), total="10.00", tipo_credito_id=tipo, estado="BORRADOR")
    _autorizar(db, t, factura)

    async def con_cobros(self, tenant, factura_id):
        return True

    monkeypatch.setattr(CuentasPorCobrarFacturaAdaptador, "tiene_cobros", con_cobros)
    session = _sesion(db)
    repo = SqlAlchemyFacturaRepository(session)
    with pytest.raises(FacturaNoCancelable):
        db.run(CancelarFacturaUseCase(repo, SqlAlchemyMovimientoRepository(session)).execute(factura, _ctx(t), "PRUEBA"))
    assert db.fila("SELECT estado::text FROM facturas WHERE id = :f", {"f": factura}) == "AUTORIZADA"


def test_http_cancelar_exige_motivo_y_detalle_muestra_secciones(cliente, db, tenants):
    t = tenants.b
    factura = _factura(db, t, _cliente(db, t), total="10.00", estado="AUTORIZADA")
    cabeceras = cliente.con(t)
    assert cabeceras.post(f"/facturas/{factura}/cancelar", json={}).status_code == 422
    assert cabeceras.post(f"/facturas/{factura}/cancelar", json={"motivo": "   "}).status_code == 422

    detalle = cabeceras.get(f"/facturas/{factura}").json()["data"]
    for clave in ("salida_inventario", "reverso_inventario", "cobros_aplicados", "error_inventario", "error_cuentas_cobrar"):
        assert clave in detalle
    assert detalle["cobros_aplicados"] == [] and detalle["anulacion"] is None

    respuesta = cabeceras.post(f"/facturas/{factura}/cancelar", json={"motivo": "ERROR DE CLIENTE"})
    assert respuesta.status_code == 200
    data = respuesta.json()["data"]
    assert data["estado"] == "CANCELADA" and data["motivo_anulacion"] == "ERROR DE CLIENTE"
    anulacion = cabeceras.get(f"/facturas/{factura}").json()["data"]["anulacion"]
    assert anulacion["motivo"] == "ERROR DE CLIENTE" and anulacion["anulado_por"] == t.usuario_id


def test_vista_previa_del_cronograma_coincide_con_las_cuotas_creadas(cliente, db, tenants):
    t = tenants.b
    cliente_id = _cliente(db, t)
    tipo = _tipo_credito(db, t, cuotas=3)
    producto = _producto(db, t, aplica=False)  # servicio: no necesita bodega
    cuerpo = {
        "tipo_receptor": "cliente",
        "cliente_id": cliente_id,
        "fecha_emision": "2026-01-10",
        "tipo_credito_id": tipo,
        "items": [{
            "producto_id": producto, "descripcion": "SERVICIO", "cantidad": "2", "precio_unitario": "10",
            "descuento_porcentaje": "0", "aplica_iva": True, "tipo_impuesto": "15",
        }],
    }
    respuesta = cliente.con(t).post("/facturas/cronograma-vista-previa", json=cuerpo)
    assert respuesta.status_code == 200
    previa = respuesta.json()["data"]
    assert previa["total"] == "23.00"
    assert len(previa["cuotas"]) == 3

    factura = _factura(db, t, cliente_id, total="23.00", tipo_credito_id=tipo, estado="BORRADOR")
    _autorizar(db, t, factura)
    creadas = [(c[0], c[1].isoformat(), str(c[2])) for c in _cuotas_sql(db, factura)]
    esperadas = [(c["numero_cuota"], c["fecha_vencimiento"], c["monto"]) for c in previa["cuotas"]]
    assert creadas == esperadas


def test_vista_previa_rechaza_credito_para_consumidor_final(cliente, db, tenants):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=3)
    producto = _producto(db, t, aplica=False)
    cuerpo = {
        "tipo_receptor": "consumidor_final",
        "fecha_emision": "2026-01-10",
        "tipo_credito_id": tipo,
        "items": [{
            "producto_id": producto, "descripcion": "SERVICIO", "cantidad": "1", "precio_unitario": "10",
            "descuento_porcentaje": "0", "aplica_iva": True, "tipo_impuesto": "15",
        }],
    }
    assert cliente.con(t).post("/facturas/cronograma-vista-previa", json=cuerpo).status_code == 400


def test_reintentar_automaticos_por_http(cliente, db, tenants, monkeypatch):
    t = tenants.b
    tipo = _tipo_credito(db, t, cuotas=2)
    factura = _factura(db, t, _cliente(db, t), total="50.00", tipo_credito_id=tipo, estado="BORRADOR")

    async def falla(self, *args, **kwargs):
        raise RuntimeError("FALLA SIMULADA DE CXC")

    monkeypatch.setattr(CuentasPorCobrarFacturaAdaptador, "generar", falla)
    _autorizar(db, t, factura)
    assert cliente.con(t).get(f"/facturas/{factura}").json()["data"]["error_cuentas_cobrar"] == "FALLA SIMULADA DE CXC"
    monkeypatch.undo()
    respuesta = cliente.con(t).post(f"/facturas/{factura}/reintentar-automaticos")
    assert respuesta.status_code == 200
    assert respuesta.json()["data"]["error_cuentas_cobrar"] is None
    assert len(_cuotas_sql(db, factura)) == 2


def test_falta_de_stock_no_tumba_la_autorizacion_y_queda_en_error_inventario(db, tenants):
    t = tenants.b
    bodega = _bodega(db, t)
    producto = _producto(db, t, aplica=True)  # sin stock: la salida debe fallar
    tipo = _tipo_credito(db, t, cuotas=1)
    factura = _factura(db, t, _cliente(db, t), total="23.00", tipo_credito_id=tipo, con_item=(producto, bodega))
    autorizada = _autorizar(db, t, factura)
    assert autorizada.estado.value == "AUTORIZADA"
    assert autorizada.error_inventario and "STOCK INSUFICIENTE" in autorizada.error_inventario
    assert autorizada.error_cuentas_cobrar is None
    assert len(_cuotas_sql(db, factura)) == 1  # la CxC sí se generó
    assert db.fila("SELECT count(*) FROM movimientos_inventario WHERE origen_id = :f", {"f": factura}) == 0


def test_tipo_de_credito_inactivo_se_rechaza(cliente, db, tenants):
    t = tenants.b
    tipo = db.fila(
        "INSERT INTO tipos_credito (empresa_id, punto_emision_id, nombre, cuotas, periodicidad, aplica_venta, "
        "aplica_compra, activo) VALUES (:e, :p, 'INACTIVO', 3, 'MENSUAL', true, true, false) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id},
    )
    producto = _producto(db, t, aplica=False)
    cuerpo = {
        "tipo_receptor": "cliente",
        "cliente_id": _cliente(db, t),
        "fecha_emision": "2026-01-10",
        "tipo_credito_id": tipo,
        "items": [{
            "producto_id": producto, "descripcion": "SERVICIO", "cantidad": "1", "precio_unitario": "10",
            "descuento_porcentaje": "0", "aplica_iva": True, "tipo_impuesto": "15",
        }],
    }
    assert cliente.con(t).post("/facturas/cronograma-vista-previa", json=cuerpo).status_code == 400


def test_detalle_muestra_salida_legada_por_nota_en_solo_lectura(cliente, db, tenants):
    from app.modules.inventario.domain.entities import LineaMovimiento, MovimientoInventario, TipoMovimiento

    t = tenants.b
    bodega = _bodega(db, t)
    producto = _producto(db, t, aplica=True)
    _ingreso(db, t, producto, bodega, 5)
    factura = _factura(db, t, _cliente(db, t), total="23.00", estado="AUTORIZADA")
    numero = db.fila("SELECT numero FROM facturas WHERE id = :f", {"f": factura})
    movimiento = MovimientoInventario(
        id=None, empresa_id=t.empresa_id, punto_emision_id=t.punto_emision_id,
        codigo=f"LEG-{next(_secuencia):06d}", tipo=TipoMovimiento.SALIDA, bodega_id=bodega,
        nota=f"Factura: {numero}, Cliente: X, Total: $23.00",
        lineas=[LineaMovimiento(producto_id=producto, cantidad=Decimal("1"), stock_origen_despues=Decimal("0"), producto_nombre="PRODUCTO LEGADO")],
    )
    db.run(SqlAlchemyMovimientoRepository(_sesion(db)).registrar_sin_commit(movimiento))

    detalle = cliente.con(t).get(f"/facturas/{factura}").json()["data"]
    assert len(detalle["salida_inventario"]) == 1
    assert detalle["salida_inventario"][0]["descripcion"].startswith(f"SALIDA POR FACTURA {numero}")
    assert len(detalle["salida_inventario"][0]["lineas"]) == 1  # el nombre sale del producto guardado
