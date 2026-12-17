"""Homologación de ítems, lote todo o nada, deshacer, eliminación y envío a Compras (contra la base local, con rollback)."""

import uuid

import pytest

from tests.comprobantes_recibidos.conftest import (
    CLAVE_FIXTURE,
    RUC_FIXTURE,
    XML_FACTURA_TEXTO,
    cargar_factura,
    categoria_de_empresa,
    clave_con_secuencial,
    clave_para_ruc,
    factura_para_ruc,
    producto_de_empresa,
    ruc_unico,
    servicio_de_empresa,
    subir_xml,
)

pytestmark = pytest.mark.integracion

RUTA = "/comprobantes-recibidos"


def _item_ids(cuerpo: dict) -> tuple[int, int]:
    """(id del ítem P-001, id del ítem SRV-1) de un detalle."""
    por_codigo = {i["codigo_principal"]: i["id"] for i in cuerpo["items"]}
    return por_codigo["P-001"], por_codigo["SRV-1"]


def _registrar_proveedor(cliente, ruc: str):
    fila = {
        "identificacion": ruc,
        "tipo_persona": "PERSONA_JURIDICA",
        "nombres": "PROVEEDOR TEST",
        "razon_social": "PROVEEDOR TEST SA",
        "activo": True,
    }
    respuesta = cliente.post(RUTA + "/proveedores/registro-lote", json={"proveedores": [fila]})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["resultados"][0]


def _proveedor_id(db, ruc: str) -> int:
    return db.fila("SELECT id FROM proveedores WHERE identificacion = :r", {"r": ruc})


def _homologar_producto_existente(cliente, comprobante_id: int, item_id: int, producto_id: int):
    return cliente.put(
        f"{RUTA}/{comprobante_id}/items/{item_id}/homologacion",
        json={"modo": "producto_existente", "producto_id": producto_id},
    )


def _homologar_servicio(cliente, comprobante_id: int, item_id: int, servicio_id: int):
    return cliente.put(
        f"{RUTA}/{comprobante_id}/items/{item_id}/homologacion",
        json={"modo": "servicio", "servicio_id": servicio_id},
    )


def _homologar_ambos(cliente, db, tenants, comprobante_id: int) -> tuple[int, int]:
    cuerpo = cliente.get(f"{RUTA}/{comprobante_id}").json()
    item_p, item_s = _item_ids(cuerpo)
    producto = producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    servicio = servicio_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    assert _homologar_producto_existente(cliente, comprobante_id, item_p, producto).status_code == 200
    assert _homologar_servicio(cliente, comprobante_id, item_s, servicio).status_code == 200
    return item_p, item_s


def test_producto_nuevo_desde_el_item_deja_estado_procesado(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    item_p, _ = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    categoria = categoria_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    codigo = "N" + uuid.uuid4().hex[:8].upper()

    respuesta = cliente.put(
        f"{RUTA}/{comprobante_id}/items/{item_p}/homologacion",
        json={"modo": "producto_nuevo", "producto": {"codigo": codigo, "nombre": "PRODUCTO NUEVO", "categoria_id": categoria, "precio_venta": "12.50"}},
    )

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "PROCESADO"
    item = next(i for i in cuerpo["items"] if i["id"] == item_p)
    assert item["homologado"] is True and item["producto_codigo"] == codigo
    acciones = [e["accion"] for e in cliente.get(RUTA + "/eventos").json()["items"]]
    assert "HOMOLOGAR" in acciones


def test_producto_nuevo_sin_categoria_responde_422(cliente):
    comprobante_id, _ = cargar_factura(cliente)
    item_p, _ = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    respuesta = cliente.put(
        f"{RUTA}/{comprobante_id}/items/{item_p}/homologacion",
        json={"modo": "producto_nuevo", "producto": {"codigo": "SINCAT", "nombre": "SIN CATEGORIA"}},
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == "La categoría es obligatoria"


def test_producto_existente_con_proveedor_guarda_precio_y_memoria(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    assert _registrar_proveedor(cliente, ruc)["ok"] is True
    item_p, _ = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    producto = producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)

    respuesta = _homologar_producto_existente(cliente, comprobante_id, item_p, producto)

    assert respuesta.status_code == 200
    proveedor = _proveedor_id(db, ruc)
    precio = db.fila(
        "SELECT precio_compra FROM productos_proveedores WHERE producto_id = :p AND proveedor_id = :v",
        {"p": producto, "v": proveedor},
    )
    assert str(precio) == "10.00"
    memoria = db.filas(
        "SELECT producto_id, servicio_id FROM codigos_producto_proveedor WHERE proveedor_id = :v AND codigo_proveedor = 'P-001'",
        {"v": proveedor},
    )
    assert memoria == [(producto, None)]


def test_servicio_no_escribe_precio_de_proveedor(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    _, item_s = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    servicio = servicio_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    proveedor = _proveedor_id(db, ruc)

    assert _homologar_servicio(cliente, comprobante_id, item_s, servicio).status_code == 200

    precios = db.fila("SELECT count(*) FROM productos_proveedores WHERE proveedor_id = :v", {"v": proveedor})
    assert precios == 0
    memoria = db.fila(
        "SELECT count(*) FROM codigos_producto_proveedor WHERE proveedor_id = :v AND codigo_proveedor = 'SRV-1' AND servicio_id = :s",
        {"v": proveedor, "s": servicio},
    )
    assert memoria == 1


def test_deshacer_quita_enlace_y_conserva_precio(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    item_p, _ = _homologar_ambos(cliente, db, tenants, comprobante_id)
    assert cliente.get(f"{RUTA}/{comprobante_id}").json()["estado"] == "HOMOLOGADO"

    respuesta = cliente.delete(f"{RUTA}/{comprobante_id}/items/{item_p}/homologacion")

    assert respuesta.status_code == 204
    cuerpo = cliente.get(f"{RUTA}/{comprobante_id}").json()
    assert cuerpo["estado"] == "PROCESADO"
    assert next(i for i in cuerpo["items"] if i["id"] == item_p)["homologado"] is False
    producto = producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    precio = db.fila(
        "SELECT precio_compra FROM productos_proveedores WHERE producto_id = :p AND proveedor_id = :v",
        {"p": producto, "v": _proveedor_id(db, ruc)},
    )
    assert str(precio) == "10.00"


def test_comprobante_registrado_no_admite_cambios(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    item_p, _ = _homologar_ambos(cliente, db, tenants, comprobante_id)
    envio = cliente.post(RUTA + "/enviar-compras", json={"comprobante_ids": [comprobante_id]})
    assert envio.json()["resultados"][0]["ok"] is True

    cambio = _homologar_servicio(cliente, comprobante_id, item_p, servicio_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id))
    deshacer = cliente.delete(f"{RUTA}/{comprobante_id}/items/{item_p}/homologacion")

    assert cambio.status_code == 409
    assert cambio.json()["detail"] == "El comprobante ya fue enviado a Compras"
    assert deshacer.status_code == 409


def test_lote_es_todo_o_nada_y_senala_la_fila(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    item_p, item_s = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    producto = producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    cuerpo = {
        "items": [
            {"comprobante_id": comprobante_id, "item_id": item_p, "modo": "producto_existente", "producto_id": producto},
            {"comprobante_id": comprobante_id, "item_id": item_s, "modo": "producto_existente", "producto_id": 999999999},
        ]
    }

    respuesta = cliente.post(RUTA + "/homologaciones/lote", json=cuerpo)

    assert respuesta.status_code == 422
    assert respuesta.json()["fila"] == 1
    detalle = cliente.get(f"{RUTA}/{comprobante_id}").json()
    assert all(i["homologado"] is False for i in detalle["items"])


def test_lote_correcto_actualiza_todas_las_filas(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    item_p, item_s = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    cuerpo = {
        "items": [
            {"comprobante_id": comprobante_id, "item_id": item_p, "modo": "producto_existente",
             "producto_id": producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)},
            {"comprobante_id": comprobante_id, "item_id": item_s, "modo": "servicio",
             "servicio_id": servicio_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)},
        ]
    }

    respuesta = cliente.post(RUTA + "/homologaciones/lote", json=cuerpo)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"actualizados": 2}
    assert cliente.get(f"{RUTA}/{comprobante_id}").json()["estado"] == "HOMOLOGADO"


def test_envio_a_compras_crea_borrador_contado_y_enlaza(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    _homologar_ambos(cliente, db, tenants, comprobante_id)

    respuesta = cliente.post(RUTA + "/enviar-compras", json={"comprobante_ids": [comprobante_id]})

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["resultados"] == [{"id": comprobante_id, "ok": True, "motivo": None}]
    detalle = cliente.get(f"{RUTA}/{comprobante_id}").json()
    assert detalle["estado"] == "REGISTRADO"
    compra_id = detalle["compra_id"]
    assert compra_id is not None
    compra = db.filas(
        "SELECT numero_documento, proveedor_id, tipo_credito_id, numero_autorizacion, xml_content IS NOT NULL "
        "FROM compras WHERE id = :c",
        {"c": compra_id},
    )[0]
    assert compra[0] == "001-001-000000123"
    assert compra[1] == _proveedor_id(db, ruc)
    contado = db.fila(
        "SELECT id FROM tipos_credito WHERE empresa_id = :e AND punto_emision_id = :p AND nombre = 'CONTADO'",
        {"e": tenants.a.empresa_id, "p": tenants.a.punto_emision_id},
    )
    assert compra[2] == contado
    assert compra[3] == detalle["numero_autorizacion"]
    assert compra[4] is True


def test_envio_sin_proveedor_registrado_se_rechaza(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    _homologar_ambos(cliente, db, tenants, comprobante_id)

    respuesta = cliente.post(RUTA + "/enviar-compras", json={"comprobante_ids": [comprobante_id]})

    resultado = respuesta.json()["resultados"][0]
    assert resultado["ok"] is False
    assert resultado["motivo"] == "El proveedor no está registrado"


def test_envio_con_tarifa_sin_equivalente_en_compras_se_rechaza(cliente, db, tenants, fake_sri):
    ruc = ruc_unico()
    modificado = factura_para_ruc(ruc).replace("<codigoPorcentaje>4<", "<codigoPorcentaje>2<")
    # El SRI autoriza el mismo contenido (tarifa 2): la carga guarda la versión autorizada.
    fake_sri.respuestas[clave_para_ruc(ruc)] = modificado
    alta = subir_xml(cliente, modificado.encode("utf-8"))
    comprobante_id = alta.json()["resultados"][0]["id"]
    _registrar_proveedor(cliente, ruc)
    _homologar_ambos(cliente, db, tenants, comprobante_id)

    respuesta = cliente.post(RUTA + "/enviar-compras", json={"comprobante_ids": [comprobante_id]})

    resultado = respuesta.json()["resultados"][0]
    assert resultado["ok"] is False
    assert resultado["motivo"] == "La tarifa de IVA del ítem no es compatible con compras"


def test_envio_de_comprobante_pendiente_se_rechaza(cliente):
    comprobante_id, _ = cargar_factura(cliente)
    respuesta = cliente.post(RUTA + "/enviar-compras", json={"comprobante_ids": [comprobante_id]})
    resultado = respuesta.json()["resultados"][0]
    assert resultado["ok"] is False
    assert resultado["motivo"] == "Todos los ítems deben estar homologados"


def test_eliminar_solo_en_pendiente(cliente, db, tenants):
    pendiente, _ = cargar_factura(cliente)
    assert cliente.delete(f"{RUTA}/{pendiente}").status_code == 204
    assert cliente.get(f"{RUTA}/{pendiente}").status_code == 404

    ruc = ruc_unico()
    homologado, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    _homologar_ambos(cliente, db, tenants, homologado)
    respuesta = cliente.delete(f"{RUTA}/{homologado}")
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "Solo se pueden eliminar comprobantes pendientes"


def test_homologar_comprobante_de_otra_empresa_responde_404(cliente, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    respuesta = cliente.con(tenants.b).put(
        f"{RUTA}/{comprobante_id}/items/1/homologacion", json={"modo": "servicio", "servicio_id": 1}
    )
    assert respuesta.status_code == 404
    assert respuesta.json()["detail"] == "Comprobante no encontrado"


def test_reconsulta_sin_respuesta_del_sri_responde_502(cliente, sri_prueba):
    comprobante_id, clave = cargar_factura(cliente)
    sri_prueba.respuestas[clave] = None
    respuesta = cliente.post(f"{RUTA}/{comprobante_id}/reconsultar-xml")
    assert respuesta.status_code == 502
    assert respuesta.json()["detail"] == "No se pudo consultar el SRI"


def cargar_factura_con_otra_clave(cliente, ruc: str):
    """Segunda factura del mismo proveedor: mismos códigos P-001 y SRV-1, secuencial 000000124 y clave recalculada."""
    clave_nueva = clave_con_secuencial(ruc, "000000124")
    xml = (
        XML_FACTURA_TEXTO.replace(CLAVE_FIXTURE, clave_nueva)
        .replace(RUC_FIXTURE, ruc)
        .replace("<secuencial>000000123</secuencial>", "<secuencial>000000124</secuencial>")
    )
    respuesta = subir_xml(cliente, xml.encode("utf-8"))
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "CREADO", resultado
    return resultado["id"], clave_nueva


def test_memoria_de_codigos_homologa_el_siguiente_comprobante_del_proveedor(cliente, db, tenants):
    ruc = ruc_unico()
    primero, _ = cargar_factura(cliente, ruc)
    _registrar_proveedor(cliente, ruc)
    _homologar_ambos(cliente, db, tenants, primero)

    segundo, _ = cargar_factura_con_otra_clave(cliente, ruc)

    detalle = cliente.get(f"{RUTA}/{segundo}").json()
    assert detalle["estado"] == "HOMOLOGADO"
    assert all(i["homologado"] for i in detalle["items"])


def test_producto_nuevo_con_precio_cero_responde_422_sin_crear(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    item_p, _ = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    categoria = categoria_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    codigo = "C" + uuid.uuid4().hex[:8].upper()

    respuesta = cliente.put(
        f"{RUTA}/{comprobante_id}/items/{item_p}/homologacion",
        json={"modo": "producto_nuevo", "producto": {"codigo": codigo, "nombre": "SIN PRECIO", "categoria_id": categoria}},
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == "El precio de venta debe ser mayor a 0"
    assert db.fila("SELECT count(*) FROM productos WHERE codigo = :c", {"c": codigo}) == 0


def test_registro_de_proveedor_sincroniza_precio_y_memoria_de_homologados(cliente, db, tenants):
    ruc = ruc_unico()
    comprobante_id, _ = cargar_factura(cliente, ruc)
    item_p, item_s = _item_ids(cliente.get(f"{RUTA}/{comprobante_id}").json())
    producto = producto_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    servicio = servicio_de_empresa(db, tenants.a.empresa_id, tenants.a.punto_emision_id)
    # Homologado antes de registrar el proveedor: no hay proveedor, así que aún no hay precio ni memoria.
    assert _homologar_producto_existente(cliente, comprobante_id, item_p, producto).status_code == 200
    assert _homologar_servicio(cliente, comprobante_id, item_s, servicio).status_code == 200
    assert _proveedor_memoria_vacia(db, ruc)

    assert _registrar_proveedor(cliente, ruc)["ok"] is True

    proveedor = _proveedor_id(db, ruc)
    precio = db.fila(
        "SELECT precio_compra FROM productos_proveedores WHERE producto_id = :p AND proveedor_id = :v",
        {"p": producto, "v": proveedor},
    )
    assert str(precio) == "10.00"
    assert db.fila("SELECT count(*) FROM productos_proveedores WHERE proveedor_id = :v", {"v": proveedor}) == 1
    memoria = db.filas(
        "SELECT codigo_proveedor, producto_id, servicio_id FROM codigos_producto_proveedor WHERE proveedor_id = :v ORDER BY codigo_proveedor",
        {"v": proveedor},
    )
    assert memoria == [("P-001", producto, None), ("SRV-1", None, servicio)]


def _proveedor_memoria_vacia(db, ruc: str) -> bool:
    return db.fila(
        "SELECT count(*) FROM codigos_producto_proveedor c JOIN proveedores p ON p.id = c.proveedor_id "
        "WHERE p.identificacion = :r",
        {"r": ruc},
    ) == 0
