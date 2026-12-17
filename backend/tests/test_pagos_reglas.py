"""Reglas puras de pagos a proveedores: cuenta bancaria, documento, fecha y anulación."""

from datetime import date

from app.modules.pagos.domain import reglas


def test_cuenta_bancaria_solo_para_formas_bancarias():
    for codigo in ("TRA001", "DEP001", "DBA001", "TDE001"):
        assert reglas.requiere_cuenta_bancaria(codigo)
    assert not reglas.requiere_cuenta_bancaria("EFE001")
    assert not reglas.requiere_cuenta_bancaria("CHE001")


def test_documento_obligatorio_salvo_efectivo():
    assert not reglas.requiere_numero_documento("EFE001")
    assert reglas.requiere_numero_documento("TRA001")
    assert reglas.requiere_numero_documento("CHE001")


def test_documento_efectivo_autogenerado_con_id():
    documento = reglas.documento_efectivo(7)
    assert documento.startswith("EFE-7-")
    assert documento == documento.upper()


def test_texto_en_mayusculas_y_vacio_es_none():
    assert reglas.texto("  abono enero ") == "ABONO ENERO"
    assert reglas.texto("   ") is None
    assert reglas.texto(None) is None


def test_fecha_no_futura():
    hoy = date(2026, 12, 16)
    assert reglas.fecha_permitida(date(2026, 12, 16), hoy)
    assert reglas.fecha_permitida(date(2026, 1, 1), hoy)
    assert not reglas.fecha_permitida(date(2026, 12, 17), hoy)


def test_solo_se_anula_un_pago_procesado():
    assert reglas.puede_anular("PROCESADO")
    assert not reglas.puede_anular("ANULADO")
    assert not reglas.puede_anular(None)


def test_numero_con_nueve_digitos():
    assert reglas.numero_texto(12) == "000000012"
