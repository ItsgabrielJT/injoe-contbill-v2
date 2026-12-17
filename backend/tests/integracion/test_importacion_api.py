"""Importación de comprobantes (XML/RIDE) y homologación de códigos: previsualizar, confirmar, CRUD.

Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente`.
Cada prueba usa RUC y códigos únicos (se reemplazan en los fixtures XML) para no chocar con datos existentes.
"""

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.integracion

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sri"
RUC_EMISOR_BASE = b"1790011122001"
RUC_COMPRADOR_BASE = b"1790012345001"
CODIGO_P_BASE = b"P-001"
CODIGO_S_BASE = b"SRV-1"
CLAVE_BASE = "1512202601179001112200110010010000001231234567810"
PREVISUALIZAR = "/compras/importar/previsualizar"
CONFIRMAR = "/compras/importar/confirmar"


@dataclass
class Datos:
    ruc: str
    codigo_p: str
    codigo_s: str
    producto_id: int
    producto2_id: int
    servicio_id: int
    proveedor_id: int | None
    comprador: str


def _ruc_unico() -> str:
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


def _xml(datos: Datos, nombre: str = "factura_v110.xml") -> bytes:
    contenido = (FIXTURES / nombre).read_bytes()
    return (
        contenido.replace(RUC_EMISOR_BASE, datos.ruc.encode())
        .replace(RUC_COMPRADOR_BASE, datos.comprador.encode())
        .replace(CODIGO_P_BASE, datos.codigo_p.encode())
        .replace(CODIGO_S_BASE, datos.codigo_s.encode())
    )


def _clave(datos: Datos) -> str:
    return CLAVE_BASE.replace(RUC_EMISOR_BASE.decode(), datos.ruc)


def _subir(cliente, nombre: str, contenido: bytes):
    """Multipart contra el endpoint de vista previa (ClienteHttp no expone `files`)."""
    return cliente._runner.run(
        cliente._cliente.post(
            cliente._ruta(PREVISUALIZAR),
            files={"archivo": (nombre, contenido, "application/octet-stream")},
            headers=cliente._cabeceras(None),
        )
    )


def _crear_datos(db, tenants, con_proveedor: bool = True) -> Datos:
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    sufijo = uuid.uuid4().hex[:8].upper()
    ruc = _ruc_unico()
    comprador = db.fila("SELECT ruc FROM empresas WHERE id = :e", {"e": e})
    proveedor_id = None
    if con_proveedor:
        proveedor_id = db.fila(
            "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, nombres, activo) "
            "VALUES (:e, :p, :r, 'ACME S.A.', true) RETURNING id",
            {"e": e, "p": p, "r": ruc},
        )
    categoria = db.fila(
        "INSERT INTO categorias_producto (empresa_id, punto_emision_id, nombre) VALUES (:e, :p, :n) RETURNING id",
        {"e": e, "p": p, "n": f"CAT IMP {sufijo}"},
    )
    codigo_p = f"P{sufijo}"
    producto_id = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO IMPORTADO', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": codigo_p, "cat": categoria},
    )
    producto2_id = db.fila(
        "INSERT INTO productos (empresa_id, punto_emision_id, codigo, nombre, categoria_id, precio_venta, "
        "tipo_impuesto, activo, aplica_inventario) VALUES (:e, :p, :c, 'PRODUCTO HOMOLOGADO', :cat, 10, '15', true, true) "
        "RETURNING id",
        {"e": e, "p": p, "c": f"H{sufijo}", "cat": categoria},
    )
    servicio_id = db.fila(
        "INSERT INTO servicios (empresa_id, punto_emision_id, codigo, nombre, precio_venta, tipo_impuesto, activo) "
        "VALUES (:e, :p, :c, 'SERVICIO TRANSPORTE', 5, '0', true) RETURNING id",
        {"e": e, "p": p, "c": f"S{sufijo}"},
    )
    return Datos(
        ruc=ruc,
        codigo_p=codigo_p,
        codigo_s=f"S{sufijo}",
        producto_id=producto_id,
        producto2_id=producto2_id,
        servicio_id=servicio_id,
        proveedor_id=proveedor_id,
        comprador=comprador,
    )


@pytest.fixture
def datos(db, tenants) -> Datos:
    return _crear_datos(db, tenants)


def _previsualizar(cliente, datos: Datos, nombre: str = "factura_v110.xml", archivo: str = "factura.xml"):
    r = _subir(cliente, archivo, _xml(datos, nombre))
    assert r.status_code == 200, r.text
    return r.json()


def _lineas_confirmar(vista: dict, datos: Datos) -> list[dict]:
    lineas = []
    for indice, linea in enumerate(vista["lineas"]):
        lineas.append(
            {
                "codigo_principal": linea["codigo_principal"],
                "descripcion": linea["descripcion"],
                "cantidad": linea["cantidad"],
                "precio_unitario": linea["precio_unitario"],
                "descuento_porcentaje": linea["descuento_porcentaje"],
                "tipo_impuesto": linea["tipo_impuesto"],
                "producto_id": datos.producto_id if indice == 0 else None,
                "servicio_id": datos.servicio_id if indice == 1 else None,
                "recordar_homologacion": indice == 0,
            }
        )
    return lineas


def _cuerpo_confirmar(vista: dict, datos: Datos, **extra) -> dict:
    base = {
        "xml_content": vista["xml_content"],
        "clave_acceso": vista["clave_acceso"],
        "numero_documento": vista["numero_documento"],
        "fecha_emision": vista["fecha_emision"],
        "proveedor_id": vista["proveedor"]["id"] if vista["proveedor"] else None,
        "lineas": _lineas_confirmar(vista, datos),
    }
    base.update(extra)
    return base


def _compra_previa(cliente, datos: Datos) -> None:
    r = cliente.post(
        "/compras/",
        json={
            "numero_documento": "001-001-000000123",
            "proveedor_id": datos.proveedor_id,
            "fecha_emision": "2026-12-01",
            "items": [
                {
                    "producto_id": datos.producto_id,
                    "descripcion": "PREVIA",
                    "cantidad": "1",
                    "precio_unitario": "10",
                    "descuento_porcentaje": "0",
                    "tipo_impuesto": "15",
                }
            ],
        },
    )
    assert r.status_code == 201, r.text


# ---------- vista previa ----------


def test_previsualiza_xml_plano_con_proveedor_y_homologacion_por_codigo(cliente, datos):
    vista = _previsualizar(cliente, datos)

    assert vista["formato"] == "XML"
    assert vista["numero_documento"] == "001-001-000000123"
    assert vista["clave_acceso"] == _clave(datos)
    assert vista["numero_autorizacion"] is None
    assert vista["proveedor"] is not None
    assert vista["proveedor_nuevo"] is None
    assert vista["xml_content"].startswith("<?xml")
    assert vista["totales"]["total"] == "70.70"
    assert vista["totales"]["iva_15"] == "2.70"
    primera, segunda = vista["lineas"]
    assert primera["sugerencia"]["origen"] == "CODIGO"
    assert primera["sugerencia"]["producto_id"] == datos.producto_id
    assert primera["sugerencia"]["homologacion_id"] is None
    assert segunda["sugerencia"]["origen"] == "CODIGO"
    assert segunda["sugerencia"]["servicio_id"] == datos.servicio_id
    assert segunda["sugerencia"]["producto_id"] is None
    assert not any("NO COINCIDE" in a for a in vista["advertencias"])


def test_previsualiza_sugiere_por_tabla_de_homologacion_antes_que_por_codigo(cliente, db, tenants, datos):
    e, p = tenants.a.empresa_id, tenants.a.punto_emision_id
    homologacion_id = db.fila(
        "INSERT INTO codigos_producto_proveedor (empresa_id, punto_emision_id, proveedor_id, codigo_proveedor, producto_id) "
        "VALUES (:e, :p, :prov, :c, :prod) RETURNING id",
        {"e": e, "p": p, "prov": datos.proveedor_id, "c": datos.codigo_p, "prod": datos.producto2_id},
    )

    vista = _previsualizar(cliente, datos)

    sugerencia = vista["lineas"][0]["sugerencia"]
    assert sugerencia["origen"] == "TABLA"
    assert sugerencia["producto_id"] == datos.producto2_id
    assert sugerencia["homologacion_id"] == homologacion_id


def test_previsualiza_redondea_precio_con_mas_de_dos_decimales_y_avisa(cliente, datos):
    contenido = _xml(datos).replace(b"<precioUnitario>10.000000", b"<precioUnitario>10.0000004")
    r = _subir(cliente, "factura.xml", contenido)

    assert r.status_code == 200, r.text
    vista = r.json()
    assert vista["lineas"][0]["precio_unitario"] == "10.000000"
    assert any("PRECIO UNITARIO 10.0000004 REDONDEADO A 10.000000" in a for a in vista["advertencias"])


def test_previsualiza_rechaza_por_content_length_sin_leer_el_cuerpo(cliente, datos):
    r = cliente._runner.run(
        cliente._cliente.post(
            cliente._ruta(PREVISUALIZAR),
            content=b"--x--",
            headers={**cliente._cabeceras(None), "Content-Type": "multipart/form-data; boundary=x",
                     "Content-Length": str(3 * 1024 * 1024)},
        )
    )

    assert r.status_code == 413


def test_confirmar_redondea_precio_enviado_con_mas_de_dos_decimales(cliente, datos):
    vista = _previsualizar(cliente, datos)
    cuerpo = _cuerpo_confirmar(vista, datos)
    cuerpo["lineas"][1]["precio_unitario"] = "50.0000004"

    r = cliente.post(CONFIRMAR, json=cuerpo)

    assert r.status_code == 201, r.text
    assert r.json()["items"][1]["precio_unitario"] == "50.00"


def test_confirmar_fallido_no_deja_proveedor_creado(cliente, db, tenants):
    datos = _crear_datos(db, tenants, con_proveedor=False)
    vista = _previsualizar(cliente, datos)
    cuerpo = _cuerpo_confirmar(
        vista,
        datos,
        proveedor_id=None,
        proveedor_nuevo={"identificacion": datos.ruc, "nombres": "ACME ATOMICO", "tipo_persona": "PERSONA_JURIDICA"},
    )
    cuerpo["lineas"][1]["servicio_id"] = 999999999  # referencia inexistente: la compra falla

    r = cliente.post(CONFIRMAR, json=cuerpo)

    assert r.status_code == 400
    proveedores = db.filas(
        "SELECT id FROM proveedores WHERE empresa_id = :e AND identificacion = :r",
        {"e": tenants.a.empresa_id, "r": datos.ruc},
    )
    assert proveedores == []


def test_previsualiza_xml_envuelto_en_autorizacion(cliente, datos):
    vista = _previsualizar(cliente, datos, "factura_autorizada.xml", "autorizada.xml")

    assert vista["numero_autorizacion"] == _clave(datos)
    assert vista["fecha_autorizacion_sri"] is not None
    assert vista["clave_acceso"] == _clave(datos)
    assert vista["totales"]["total"] == "70.70"


def test_previsualiza_ride_pdf_extrae_clave_y_numero(cliente, datos):
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(40, 800, "FACTURA")
    pdf.drawString(40, 780, f"RUC: {datos.ruc}")
    pdf.drawString(40, 760, "No. 001-001-000000123")
    pdf.drawString(40, 740, f"CLAVE DE ACCESO: {_clave(datos)}")
    pdf.drawString(40, 720, "FECHA DE EMISION: 15/12/2026")
    pdf.drawString(40, 700, "VALOR TOTAL: $70.70")
    pdf.save()

    r = _subir(cliente, "ride.pdf", buffer.getvalue())

    assert r.status_code == 200, r.text
    vista = r.json()
    assert vista["formato"] == "RIDE"
    assert vista["clave_acceso"] == _clave(datos)
    assert vista["numero_documento"] == "001-001-000000123"
    assert vista["emisor"]["ruc"] == datos.ruc
    assert vista["lineas"] == []
    assert any("LÍNEAS NO LEÍDAS" in a for a in vista["advertencias"])


def test_previsualiza_de_otro_tenant_no_ve_el_proveedor(cliente, tenants, datos):
    r = _subir(cliente.con(tenants.b), "factura.xml", _xml(datos))

    assert r.status_code == 200, r.text
    vista = r.json()
    assert vista["proveedor"] is None
    assert vista["proveedor_nuevo"]["identificacion"] == datos.ruc


def test_previsualiza_avisa_si_el_comprador_no_es_la_empresa(cliente, datos):
    datos_ajenos = Datos(**{**datos.__dict__, "comprador": _ruc_unico()})
    vista = _previsualizar(cliente, datos_ajenos)

    assert any("NO COINCIDE CON EL RUC DE LA EMPRESA" in a for a in vista["advertencias"])


def test_previsualiza_xml_duplicado_devuelve_409(cliente, datos):
    _compra_previa(cliente, datos)

    r = _subir(cliente, "factura.xml", _xml(datos))

    assert r.status_code == 409
    assert "YA EXISTE UNA COMPRA" in r.json()["detail"]


def test_previsualiza_rechaza_xml_con_doctype(cliente):
    malicioso = b'<?xml version="1.0"?><!DOCTYPE factura [<!ENTITY x SYSTEM "file:///etc/passwd">]><factura>&x;</factura>'

    r = _subir(cliente, "malicioso.xml", malicioso)

    assert r.status_code == 400
    assert "DOCTYPE" in r.json()["detail"]


def test_previsualiza_rechaza_extension_no_soportada(cliente):
    r = _subir(cliente, "factura.exe", b"MZ\x90\x00")

    assert r.status_code == 415


def test_previsualiza_rechaza_archivo_mayor_a_dos_megas(cliente):
    grande = b"<factura>" + b" " * (2 * 1024 * 1024)

    r = _subir(cliente, "grande.xml", grande)

    assert r.status_code == 413


def test_previsualiza_requiere_sesion(cliente):
    r = _subir(cliente.sin_token(), "f.xml", b"<factura/>")

    assert r.status_code in (401, 403)


# ---------- confirmar ----------


def test_confirmar_crea_borrador_con_totales_del_xml_y_recuerda_homologacion(cliente, db, datos):
    vista = _previsualizar(cliente, datos, "factura_autorizada.xml", "autorizada.xml")

    r = cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos))

    assert r.status_code == 201, r.text
    compra = r.json()
    assert compra["estado"] == "BORRADOR"
    assert compra["numero_documento"] == "001-001-000000123"
    assert compra["numero_autorizacion"] == _clave(datos)
    assert compra["fecha_autorizacion_sri"] is not None
    assert compra["totales"]["imponible"] == "18.00"
    assert compra["totales"]["imponible_0"] == "50.00"
    assert compra["totales"]["iva"] == "2.70"
    assert compra["totales"]["total"] == "70.70"

    xml_guardado = db.fila("SELECT xml_content FROM compras WHERE id = :id", {"id": compra["id"]})
    assert xml_guardado.startswith("<?xml")
    homologacion = db.filas(
        "SELECT producto_id FROM codigos_producto_proveedor WHERE proveedor_id = :p AND codigo_proveedor = :c",
        {"p": datos.proveedor_id, "c": datos.codigo_p},
    )
    assert homologacion == [(datos.producto_id,)]


def test_confirmar_sin_recordar_no_guarda_homologacion(cliente, db, datos):
    vista = _previsualizar(cliente, datos)
    cuerpo = _cuerpo_confirmar(vista, datos)
    for linea in cuerpo["lineas"]:
        linea["recordar_homologacion"] = False

    r = cliente.post(CONFIRMAR, json=cuerpo)

    assert r.status_code == 201, r.text
    filas = db.filas(
        "SELECT id FROM codigos_producto_proveedor WHERE proveedor_id = :p", {"p": datos.proveedor_id}
    )
    assert filas == []


def test_confirmar_crea_proveedor_nuevo_desde_los_datos_sugeridos(cliente, db, tenants):
    datos = _crear_datos(db, tenants, con_proveedor=False)
    vista = _previsualizar(cliente, datos)
    assert vista["proveedor"] is None
    sugerido = vista["proveedor_nuevo"]

    cuerpo = _cuerpo_confirmar(
        vista,
        datos,
        proveedor_id=None,
        proveedor_nuevo={
            "identificacion": sugerido["identificacion"],
            "nombres": "ACME SOCIEDAD ANONIMA",
            "razon_social": "ACME SOCIEDAD ANONIMA",
            "tipo_persona": "PERSONA_JURIDICA",
        },
    )
    r = cliente.post(CONFIRMAR, json=cuerpo)

    assert r.status_code == 201, r.text
    proveedores = db.filas(
        "SELECT id FROM proveedores WHERE empresa_id = :e AND identificacion = :r",
        {"e": tenants.a.empresa_id, "r": datos.ruc},
    )
    assert len(proveedores) == 1


def test_confirmar_exige_proveedor_existente_o_nuevo_pero_no_ambos(cliente, datos):
    vista = _previsualizar(cliente, datos)
    nuevo = {"identificacion": datos.ruc, "nombres": "ACME", "tipo_persona": "PERSONA_JURIDICA"}

    ninguno = cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos, proveedor_id=None, proveedor_nuevo=None))
    ambos = cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos, proveedor_nuevo=nuevo))

    assert ninguno.status_code == 400
    assert ambos.status_code == 400


def test_confirmar_rechaza_xml_cuya_clave_no_coincide(cliente, datos):
    vista = _previsualizar(cliente, datos)

    r = cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos, clave_acceso="9" * 49))

    assert r.status_code == 400
    assert "CLAVE DE ACCESO" in r.json()["detail"]


def test_confirmar_duplicado_devuelve_409(cliente, datos):
    vista = _previsualizar(cliente, datos)
    _compra_previa(cliente, datos)

    r = cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos))

    assert r.status_code == 409


# ---------- homologaciones ----------


def test_homologaciones_listar_eliminar_y_aislamiento(cliente, tenants, datos):
    vista = _previsualizar(cliente, datos)
    assert cliente.post(CONFIRMAR, json=_cuerpo_confirmar(vista, datos)).status_code == 201

    listado = cliente.get("/compras/homologaciones", params={"proveedor_id": datos.proveedor_id})
    assert listado.status_code == 200, listado.text
    filas = listado.json()
    assert len(filas) == 1
    assert filas[0]["codigo_proveedor"] == datos.codigo_p
    assert filas[0]["producto_id"] == datos.producto_id
    assert filas[0]["origen"] == "PRODUCTO"
    homologacion_id = filas[0]["id"]

    ajeno = cliente.con(tenants.b).get("/compras/homologaciones", params={"proveedor_id": datos.proveedor_id})
    assert ajeno.json() == []
    ajeno_borra = cliente.con(tenants.b).delete(f"/compras/homologaciones/{homologacion_id}")
    assert ajeno_borra.status_code == 404

    borrar = cliente.delete(f"/compras/homologaciones/{homologacion_id}")
    assert borrar.status_code == 204
    assert cliente.get("/compras/homologaciones", params={"proveedor_id": datos.proveedor_id}).json() == []
    assert cliente.delete(f"/compras/homologaciones/{homologacion_id}").status_code == 404
