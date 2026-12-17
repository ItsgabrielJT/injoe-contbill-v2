"""Parser TXT del SRI y reglas puras de comprobantes recibidos (sin base de datos)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.comprobantes_recibidos.domain import reglas
from app.modules.comprobantes_recibidos.domain.exceptions import ArchivoSuperaLimite, TxtInvalido
from app.modules.comprobantes_recibidos.domain.txt import MAX_TXT_BYTES, parsear_txt
from app.modules.inventario.domain.entities import TipoImpuesto

CABECERA = "\t".join([
    "RUC_EMISOR", "RAZON_SOCIAL_EMISOR", "TIPO_COMPROBANTE", "SERIE_COMPROBANTE", "CLAVE_ACCESO",
    "FECHA_AUTORIZACION", "FECHA_EMISION", "IDENTIFICACION_RECEPTOR", "VALOR_SIN_IMPUESTOS", "IVA",
    "IMPORTE_TOTAL", "NUMERO_DOCUMENTO_MODIFICADO",
])
LINEA_1 = (
    "1591728288001\tESTACION DE SERVICIOS AMAZONICOS ESAM S.A.S.\tFactura\t004-011-000016703\t"
    "0212202601159172828800120040110000167030000099919\t02/12/2026 16:53:20\t02/12/2026\t1722879176\t"
    "17.39\t2.61\t20\t"
)
LINEA_2 = (
    "1790016919001\tCORPORACION FAVORITA C.A.\tFactura\t121-105-000326055\t"
    "0212202601179001691900121211050003260550715012911\t02/12/2026 20:12:16\t02/12/2026\t1722879176\t"
    "14.5\t.77\t15.28\t"
)


def _txt(*lineas: str) -> bytes:
    return ("\n".join(lineas) + "\n").encode("utf-8")


def test_parsea_filas_reales_y_omite_lineas_vacias():
    filas = parsear_txt(_txt(CABECERA, "", LINEA_1, "   ", LINEA_2))
    assert len(filas) == 2
    assert filas[0].ruc_emisor == "1591728288001"
    assert filas[0].fecha_emision == date(2026, 12, 2)
    assert filas[0].importe_total == Decimal("20")
    assert filas[1].iva == Decimal("0.77")  # decimal con punto sin cero inicial
    assert filas[1].numero_documento_modificado is None


def test_cabecera_distinta_y_tamano_excedido_se_rechazan():
    with pytest.raises(TxtInvalido):
        parsear_txt(_txt(CABECERA.replace("CLAVE_ACCESO", "CLAVE"), LINEA_1))
    with pytest.raises(ArchivoSuperaLimite):
        parsear_txt(b"x" * (MAX_TXT_BYTES + 1))
    assert MAX_TXT_BYTES == 2 * 1024 * 1024


def test_fecha_invalida_o_vacio_se_rechaza():
    roto = LINEA_1.replace("02/12/2026\t1722879176", "2026-12-02\t1722879176")
    with pytest.raises(TxtInvalido):
        parsear_txt(_txt(CABECERA, roto))
    with pytest.raises(TxtInvalido):
        parsear_txt(b"   \n\n")


def test_estado_derivado():
    assert reglas.derivar_estado(3, 0) == "PENDIENTE"
    assert reglas.derivar_estado(3, 1) == "PROCESADO"
    assert reglas.derivar_estado(3, 2) == "PROCESADO"
    assert reglas.derivar_estado(3, 3) == "HOMOLOGADO"
    assert reglas.derivar_estado(0, 0) == "PENDIENTE"


def test_receptor_acepta_ruc_y_cedula_base():
    assert reglas.receptor_corresponde("1722879176001", "1722879176001")
    assert reglas.receptor_corresponde("1722879176001", "1722879176")
    assert not reglas.receptor_corresponde("1722879176001", "1790016919001")
    assert not reglas.receptor_corresponde("1722879176001", None)


def test_tipo_identificacion_por_longitud():
    assert reglas.tipo_identificacion("1722879176001") == "RUC"
    assert reglas.tipo_identificacion("1722879176") == "CEDULA"
    assert reglas.tipo_identificacion("AB123456") == "PASAPORTE"


def test_mapeo_iva_por_codigo_sri():
    assert reglas.tipo_iva_del_item("0", Decimal("0")) is TipoImpuesto.CERO
    assert reglas.tipo_iva_del_item("4", Decimal("15")) is TipoImpuesto.QUINCE
    assert reglas.tipo_iva_del_item("5", Decimal("5")) is TipoImpuesto.CINCO
    assert reglas.tipo_iva_del_item("6", Decimal("0")) is TipoImpuesto.NO_OBJETO
    assert reglas.tipo_iva_del_item("7", Decimal("0")) is TipoImpuesto.EXENTO_IVA


@pytest.mark.parametrize("codigo", ["2", "3", "8", "10"])
def test_tarifas_sin_equivalente_en_injoe(codigo):
    assert reglas.tipo_iva_del_item(codigo, Decimal("12")) is None


def test_sin_codigo_se_usa_la_tarifa_como_respaldo():
    assert reglas.tipo_iva_del_item(None, Decimal("15")) is TipoImpuesto.QUINCE
    assert reglas.tipo_iva_del_item(None, Decimal("5")) is TipoImpuesto.CINCO
    assert reglas.tipo_iva_del_item(None, Decimal("0")) is TipoImpuesto.CERO


def test_tarifa_numerica_del_item():
    assert reglas.tarifa_iva("4") == Decimal("15")
    assert reglas.tarifa_iva("2") == Decimal("12")
    assert reglas.tarifa_iva(None) == Decimal("0")


def test_descuento_en_porcentaje_sobre_bruto_y_acotado():
    assert reglas.descuento_porcentaje(Decimal("1.00"), Decimal("2"), Decimal("10")) == Decimal("5.00")
    assert reglas.descuento_porcentaje(Decimal("0"), Decimal("2"), Decimal("10")) == Decimal("0")
    assert reglas.descuento_porcentaje(Decimal("50"), Decimal("1"), Decimal("10")) == Decimal("100")


def test_precio_sin_impuesto_redondeado():
    assert reglas.precio_sin_impuesto(Decimal("2"), Decimal("10.005"), Decimal("1")) == Decimal("19.01")


def test_clave_de_acceso_valida_contra_el_documento():
    # Clave real de la fixture de pruebas (factura_v110.xml): fecha, tipo 01, RUC, establecimiento, secuencial y DV.
    clave = "1512202601179001112200110010010000001231234567810"
    base = dict(
        fecha_emision=date(2026, 12, 15),
        ruc="1790011122001",
        establecimiento="001",
        punto_emision="001",
        secuencial="000000123",
        clave_del_xml=clave,
    )
    assert reglas.clave_corresponde_documento(clave, **base) is True
    assert reglas.clave_corresponde_documento(clave, **{**base, "secuencial": "000000124"}) is False
    assert reglas.clave_corresponde_documento(clave[:-1] + "1", **{**base, "clave_del_xml": None}) is False
    assert reglas.clave_corresponde_documento("123", **base) is False
