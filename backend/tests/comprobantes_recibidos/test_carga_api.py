"""API de comprobantes recibidos: carga XML y por clave, TXT, listado, autenticación y aislamiento por tenant."""

import pytest

from tests.comprobantes_recibidos.conftest import (
    CLAVE_FIXTURE,
    XML_FACTURA_TEXTO,
    clave_para_ruc,
    cargar_factura,
    clave_unica,
    factura_para_ruc,
    ruc_unico,
    subir_txt,
    subir_xml,
)

pytestmark = pytest.mark.integracion

RUTA = "/comprobantes-recibidos"


def test_listado_sin_token_responde_401(cliente):
    respuesta = cliente.sin_token().get(RUTA + "/")
    assert respuesta.status_code == 401


def test_listado_vacio_responde_200(cliente):
    respuesta = cliente.get(RUTA + "/")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["items"] == [] and cuerpo["total"] == 0
    assert cuerpo["page"] == 1 and cuerpo["size"] == 50


def test_xml_valido_crea_comprobante_con_detalle(cliente):
    comprobante_id, clave = cargar_factura(cliente)

    detalle = cliente.get(f"{RUTA}/{comprobante_id}")
    assert detalle.status_code == 200
    cuerpo = detalle.json()
    assert cuerpo["estado"] == "PENDIENTE"
    assert cuerpo["numero_autorizacion"] == clave
    assert cuerpo["numero_documento"] == "001-001-000000123"
    assert cuerpo["tiene_xml"] is True
    assert cuerpo["importe_total"] == "70.70"
    # Recalculado desde ítems: 2 × 10.00 − descuento 2.00 + 1 × 50.00 = 68.00 (el XML trae 70.00 bruto).
    assert cuerpo["valor_sin_impuestos"] == "68.00"
    assert len(cuerpo["items"]) == 2
    primero = cuerpo["items"][0]
    assert primero["codigo_principal"] == "P-001"
    assert primero["codigo_auxiliar"] == "AUX-001"
    assert primero["homologado"] is False
    assert primero["codigo_impuesto"] == "2"


def test_xml_que_no_es_factura_queda_error_en_201(cliente):
    respuesta = subir_xml(cliente, b"<otra><cosa/></otra>")
    assert respuesta.status_code == 201
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "El XML no es una factura válida"
    assert resultado["id"] is None


def test_xml_duplicado_queda_omitido(cliente):
    ruc = ruc_unico()
    cargar_factura(cliente, ruc)
    respuesta = subir_xml(cliente, factura_para_ruc(ruc).encode("utf-8"))
    resultado = respuesta.json()["resultados"][0]
    assert respuesta.status_code == 201
    assert resultado["estado"] == "OMITIDO"
    assert resultado["motivo"] == "Ya creada"


def test_clave_con_formato_invalido_queda_error_en_201(cliente):
    respuesta = cliente.post(RUTA + "/importar/clave-acceso", json={"claves_acceso": ["123", "  "]})
    assert respuesta.status_code == 201
    estados = respuesta.json()["resultados"]
    assert all(r["estado"] == "ERROR" for r in estados)
    assert estados[0]["motivo"] == "La clave de acceso debe tener 49 dígitos"


def test_clave_duplicada_se_omite_sin_consultar_sri(cliente, sri_prueba):
    _, clave = cargar_factura(cliente)
    sri_prueba.llamadas.clear()
    respuesta = cliente.post(RUTA + "/importar/clave-acceso", json={"claves_acceso": [clave]})
    assert respuesta.json()["resultados"][0]["estado"] == "OMITIDO"
    assert sri_prueba.llamadas == []


def test_clave_con_sri_caido_queda_error(cliente, sri_prueba):
    clave = clave_unica()
    sri_prueba.respuestas[clave] = None
    respuesta = cliente.post(RUTA + "/importar/clave-acceso", json={"claves_acceso": [clave]})
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "No se pudo consultar el SRI"


def test_clave_consulta_sri_y_crea_comprobante(cliente, sri_prueba):
    clave = clave_unica()
    respuesta = cliente.post(RUTA + "/importar/clave-acceso", json={"claves_acceso": [clave]})
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "CREADO"
    assert sri_prueba.llamadas == [clave]
    detalle = cliente.get(f"{RUTA}/{resultado['id']}").json()
    assert detalle["numero_autorizacion"] == clave


def test_receptor_que_no_corresponde_queda_error(cliente, sri_prueba):
    otro_receptor = XML_FACTURA_TEXTO.replace("1790012345001", "1700000000001")
    # El SRI autoriza el mismo contenido: la comparación pasa y la regla de receptor es la que rechaza.
    sri_prueba.respuestas[CLAVE_FIXTURE] = otro_receptor
    respuesta = subir_xml(cliente, otro_receptor.encode("utf-8"))
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "Receptor no corresponde a la empresa"


def test_txt_con_cabecera_invalida_responde_422(cliente):
    contenido = b"CABECERA\tMALA\n1\t2\n"
    respuesta = subir_txt(cliente, "comprobantes.txt", contenido)
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == "El archivo no es un TXT de comprobantes recibidos del SRI"


def test_txt_que_no_es_txt_responde_422(cliente):
    respuesta = subir_txt(cliente, "datos.xml", b"<x/>")
    assert respuesta.status_code == 422


def test_txt_valido_responde_202_y_crea_job(cliente, ejecutor_prueba):
    cabecera = (
        "RUC_EMISOR\tRAZON_SOCIAL_EMISOR\tTIPO_COMPROBANTE\tSERIE_COMPROBANTE\tCLAVE_ACCESO\t"
        "FECHA_AUTORIZACION\tFECHA_EMISION\tIDENTIFICACION_RECEPTOR\tVALOR_SIN_IMPUESTOS\tIVA\t"
        "IMPORTE_TOTAL\tNUMERO_DOCUMENTO_MODIFICADO"
    )
    linea = (
        "1790011122001\tPROVEEDOR TEST\tFactura\t001-001-000000123\t" + clave_unica() + "\t"
        "15/12/2026 10:00:00\t15/12/2026\t1790012345001\t70.00\t10.50\t80.50\t"
    )
    contenido = f"{cabecera}\n{linea}\n".encode("utf-8")
    respuesta = subir_txt(cliente, "comprobantes.txt", contenido)
    assert respuesta.status_code == 202
    assert isinstance(respuesta.json()["id"], int)


def test_job_en_curso_bloquea_segunda_carga_con_409(cliente, ejecutor_prueba):
    cabecera = (
        "RUC_EMISOR\tRAZON_SOCIAL_EMISOR\tTIPO_COMPROBANTE\tSERIE_COMPROBANTE\tCLAVE_ACCESO\t"
        "FECHA_AUTORIZACION\tFECHA_EMISION\tIDENTIFICACION_RECEPTOR\tVALOR_SIN_IMPUESTOS\tIVA\t"
        "IMPORTE_TOTAL\tNUMERO_DOCUMENTO_MODIFICADO"
    )
    contenido = f"{cabecera}\n".encode("utf-8")
    primera = subir_txt(cliente, "a.txt", contenido)
    segunda = subir_txt(cliente, "b.txt", contenido)
    assert primera.status_code == 202
    assert segunda.status_code == 409
    assert segunda.json()["detail"] == "Ya hay una carga en curso"


def test_tenant_b_no_ve_comprobantes_de_tenant_a(cliente, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    respuesta = cliente.con(tenants.b).get(f"{RUTA}/{comprobante_id}")
    assert respuesta.status_code == 404
    assert respuesta.json()["detail"] == "Comprobante no encontrado"
    listado = cliente.con(tenants.b).get(RUTA + "/").json()
    assert listado["total"] == 0


def test_eventos_registran_la_carga(cliente):
    cargar_factura(cliente)
    respuesta = cliente.get(RUTA + "/eventos")
    assert respuesta.status_code == 200
    acciones = [e["accion"] for e in respuesta.json()["items"]]
    assert "CARGAR" in acciones


def test_xml_sin_confirmacion_del_sri_queda_error(cliente, sri_prueba):
    ruc = ruc_unico()
    sri_prueba.respuestas[clave_para_ruc(ruc)] = None
    respuesta = subir_xml(cliente, factura_para_ruc(ruc).encode("utf-8"))
    resultado = respuesta.json()["resultados"][0]
    assert respuesta.status_code == 201
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "No se pudo verificar con el SRI"


def test_xml_que_no_coincide_con_lo_autorizado_queda_error(cliente, sri_prueba):
    ruc = ruc_unico()
    clave = clave_para_ruc(ruc)
    sri_prueba.respuestas[clave] = factura_para_ruc(ruc).replace("<importeTotal>70.70<", "<importeTotal>99.99<")
    resultado = subir_xml(cliente, factura_para_ruc(ruc).encode("utf-8")).json()["resultados"][0]
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "El XML no coincide con el autorizado por el SRI"
    assert cliente.get(RUTA + "/").json()["total"] == 0


def test_listado_no_trae_el_xml_pero_indica_que_lo_tiene(cliente):
    cargar_factura(cliente)
    respuesta = cliente.get(RUTA + "/")
    fila = respuesta.json()["items"][0]
    assert fila["tiene_xml"] is True
    assert "xml_contenido" not in fila
