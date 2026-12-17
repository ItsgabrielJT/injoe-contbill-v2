"""Movimientos de inventario de documentos (inventario/public.py) y origen en el registro manual. Con rollback."""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.modules.inventario import public
from app.modules.inventario.application.dto import ContextoTenant
from app.modules.inventario.domain.exceptions import BodegaNoEncontrada, ProductoNoEncontrado, StockInsuficiente
from app.shared.application.trazabilidad import OrigenDocumento

def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores o clientes de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


pytestmark = pytest.mark.integracion


def _tenant(t) -> ContextoTenant:
    return ContextoTenant(empresa_id=t.empresa_id, punto_emision_id=t.punto_emision_id, usuario_id=t.usuario_id)


def _origen(id_doc: int, tipo: str = "COMPRA", motivo: str | None = None, usuario_nombre: str | None = "ADMINISTRADOR CONTBILL"):
    return OrigenDocumento(
        tipo=tipo,
        id=id_doc,
        numero="001-002-000000045",
        fecha=date(2026, 12, 16),
        tercero_nombre="ACME S.A.",
        tercero_identificacion=_identificacion_unica(),
        usuario_id=1,
        motivo=motivo,
        etiqueta_tercero="PROVEEDOR",
        usuario_nombre=usuario_nombre,
    )


@pytest.fixture
def inventario(db, tenants):
    """Bodega y dos productos del tenant A (uno con inventario, otro sin control de inventario)."""
    t = tenants.a
    bodega = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, 'BODEGA PRUEBA', TRUE) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id},
    )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, 'CAT PRUEBA', TRUE) RETURNING id",
        {"e": t.empresa_id, "p": t.punto_emision_id},
    )

    def producto(codigo: str, aplica: bool) -> int:
        return db.fila(
            "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, tipo_impuesto, "
            "aplica_inventario, activo) VALUES (:e, :p, :c, :n, :cat, 10, '15', :aplica, TRUE) RETURNING id",
            {"e": t.empresa_id, "p": t.punto_emision_id, "c": codigo, "n": f"PRODUCTO {codigo}", "cat": categoria, "aplica": aplica},
        )

    return {"bodega": bodega, "con": producto("PR-CON", True), "sin": producto("PR-SIN", False)}


def _stock(db, producto_id: int, bodega_id: int) -> Decimal:
    fila = db.filas(
        "SELECT cantidad FROM existencias WHERE producto_id = :p AND bodega_id = :b", {"p": producto_id, "b": bodega_id}
    )
    return Decimal(fila[0][0]) if fila else Decimal("0")


def test_ingreso_agrupa_lineas_y_guarda_origen(db, tenants, inventario):
    sesion = db.sesion()
    movimiento = db.run(
        public.registrar_movimiento_documento(
            sesion,
            _tenant(tenants.a),
            "INGRESO",
            inventario["bodega"],
            [
                public.LineaDocumento(inventario["con"], Decimal("5")),
                public.LineaDocumento(inventario["con"], Decimal("2")),
                public.LineaDocumento(inventario["sin"], Decimal("9")),  # sin inventario: se omite
            ],
            _origen(99),
        )
    )
    assert movimiento is not None and movimiento.id and movimiento.codigo
    assert [(l.producto_id, l.cantidad) for l in movimiento.lineas] == [(inventario["con"], Decimal("7"))]
    assert _stock(db, inventario["con"], inventario["bodega"]) == Decimal("7")
    assert movimiento.origen_tipo == "COMPRA" and movimiento.origen_id == 99
    assert movimiento.usuario_id == tenants.a.usuario_id and movimiento.tercero_nombre == "ACME S.A."


def test_documento_sin_productos_con_inventario_no_registra_nada(db, tenants, inventario):
    antes = db.fila("SELECT COUNT(*) FROM movimientos_inventario WHERE empresa_id = :e", {"e": tenants.a.empresa_id})
    resultado = db.run(
        public.registrar_movimiento_documento(
            db.sesion(), _tenant(tenants.a), "INGRESO", inventario["bodega"],
            [public.LineaDocumento(inventario["sin"], Decimal("1"))], _origen(98),
        )
    )
    assert resultado is None
    assert db.fila("SELECT COUNT(*) FROM movimientos_inventario WHERE empresa_id = :e", {"e": tenants.a.empresa_id}) == antes


def test_salida_sin_stock_da_error_claro(db, tenants, inventario):
    sesion = db.sesion()
    db.run(public.registrar_movimiento_documento(sesion, _tenant(tenants.a), "INGRESO", inventario["bodega"],
                                                 [public.LineaDocumento(inventario["con"], Decimal("7"))], _origen(10)))
    with pytest.raises(StockInsuficiente) as error:
        db.run(public.registrar_movimiento_documento(sesion, _tenant(tenants.a), "SALIDA", inventario["bodega"],
                                                     [public.LineaDocumento(inventario["con"], Decimal("8"))], _origen(11)))
    assert "DISPONIBLE 7" in error.value.mensaje and "REQUERIDO 8" in error.value.mensaje
    assert "BODEGA PRUEBA" in error.value.mensaje
    assert _stock(db, inventario["con"], inventario["bodega"]) == Decimal("7")


def test_bodega_y_producto_ajenos_al_tenant(db, tenants, inventario):
    sesion = db.sesion()
    with pytest.raises(BodegaNoEncontrada):
        db.run(public.registrar_movimiento_documento(sesion, _tenant(tenants.b), "INGRESO", inventario["bodega"],
                                                     [public.LineaDocumento(inventario["con"], Decimal("1"))], _origen(20)))
    bodega_b = db.fila(
        "INSERT INTO bodegas (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, 'BODEGA B', TRUE) RETURNING id",
        {"e": tenants.b.empresa_id, "p": tenants.b.punto_emision_id},
    )
    with pytest.raises(ProductoNoEncontrado):
        db.run(public.registrar_movimiento_documento(sesion, _tenant(tenants.b), "INGRESO", bodega_b,
                                                     [public.LineaDocumento(inventario["con"], Decimal("1"))], _origen(21)))


def test_codigos_de_lote_unicos_en_la_transaccion(db, tenants, inventario):
    sesion = db.sesion()
    codigos = []
    for i in range(25):
        mov = db.run(public.registrar_movimiento_documento(sesion, _tenant(tenants.a), "INGRESO", inventario["bodega"],
                                                           [public.LineaDocumento(inventario["con"], Decimal("1"))], _origen(300 + i)))
        codigos.append(mov.codigo)
    assert len(set(codigos)) == 25


def test_reverso_idempotente_y_listado_con_descripcion(db, tenants, inventario):
    sesion = db.sesion()
    t = _tenant(tenants.a)
    db.run(public.registrar_movimiento_documento(sesion, t, "INGRESO", inventario["bodega"],
                                                 [public.LineaDocumento(inventario["con"], Decimal("7"))], _origen(50)))
    reversos = db.run(public.revertir_movimientos_documento(
        sesion, t, "COMPRA", 50, _origen(50, motivo="ERROR EN CANTIDADES")))
    assert len(reversos) == 1
    reverso = reversos[0]
    assert reverso.tipo.value == "SALIDA" and reverso.movimiento_reversado_id is not None
    assert _stock(db, inventario["con"], inventario["bodega"]) == Decimal("0")

    assert db.run(public.revertir_movimientos_documento(sesion, t, "COMPRA", 50, _origen(50, motivo="OTRO"))) == []
    assert _stock(db, inventario["con"], inventario["bodega"]) == Decimal("0")

    listado = db.run(public.listar_movimientos_documento(sesion, t, "COMPRA", 50))
    assert len(listado) == 2
    descripciones = [item.descripcion for item in listado]
    assert descripciones[0].startswith("INGRESO POR COMPRA 001-002-000000045")
    assert descripciones[1].startswith("REVERSO POR ANULACIÓN DE COMPRA 001-002-000000045")
    assert "PROVEEDOR: ACME S.A." in descripciones[1] and "MOTIVO: ERROR EN CANTIDADES" in descripciones[1]
    assert "USUARIO: ADMINISTRADOR CONTBILL" in descripciones[1]
    assert listado[1].movimiento.usuario_nombre == tenants.a.nombre_usuario


def test_reverso_que_dejaria_stock_negativo_falla_sin_crear_nada(db, tenants, inventario):
    sesion = db.sesion()
    t = _tenant(tenants.a)
    db.run(public.registrar_movimiento_documento(sesion, t, "INGRESO", inventario["bodega"],
                                                 [public.LineaDocumento(inventario["con"], Decimal("4"))], _origen(60)))
    db.run(public.registrar_movimiento_documento(sesion, t, "SALIDA", inventario["bodega"],
                                                 [public.LineaDocumento(inventario["con"], Decimal("3"))], _origen(61)))
    antes = db.fila("SELECT COUNT(*) FROM movimientos_inventario WHERE origen_tipo = 'COMPRA' AND origen_id = 60")
    with pytest.raises(StockInsuficiente) as error:
        db.run(public.revertir_movimientos_documento(sesion, t, "COMPRA", 60, _origen(60, motivo="X")))
    assert "DISPONIBLE 1" in error.value.mensaje and "REQUERIDO 4" in error.value.mensaje
    assert db.fila("SELECT COUNT(*) FROM movimientos_inventario WHERE origen_tipo = 'COMPRA' AND origen_id = 60") == antes
    assert _stock(db, inventario["con"], inventario["bodega"]) == Decimal("1")


def test_movimiento_manual_guarda_usuario_del_token(cliente, tenants, inventario):
    r = cliente.post("/movimientos-inventario/", json={
        "tipo": "INGRESO",
        "bodega_id": inventario["bodega"],
        "items": [{"producto_id": inventario["con"], "cantidad": "3"}],
        "nota": "AJUSTE DE PRUEBA",
    })
    assert r.status_code == 201, r.text
    datos = r.json()["data"]
    assert datos["usuario_id"] == tenants.a.usuario_id
    assert datos["usuario_nombre"] == tenants.a.nombre_usuario
    assert datos["origen_tipo"] is None and datos["movimiento_reversado_id"] is None
