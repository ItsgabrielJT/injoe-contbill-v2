"""Reglas puras de formas de pago en catálogos: normalización, clave única y formas del sistema."""

import pytest

from app.modules.catalogos.domain import reglas
from app.modules.catalogos.domain.entities import Catalogo
from app.modules.catalogos.domain.exceptions import DatosInvalidos


def _datos(**extra):
    base = {"codigo": " ch-01 ", "nombre": "cheque", "descripcion": "", "forma_pago_sri_id": "20"}
    base.update(extra)
    return base


def test_normalizar_forma_pago_pasa_a_mayusculas_y_tipa_campos():
    valores = reglas.normalizar(Catalogo.FORMAS_PAGO, _datos())
    assert valores == {
        "codigo": "CH-01",
        "nombre": "CHEQUE",
        "descripcion": None,
        "forma_pago_sri_id": 20,
        "aplica_venta": True,
        "aplica_compra": True,
    }


def test_normalizar_forma_pago_respeta_aplica_explicito():
    valores = reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(aplica_venta=False, aplica_compra=False))
    assert valores["aplica_venta"] is False
    assert valores["aplica_compra"] is False


def test_normalizar_forma_pago_exige_forma_sri():
    with pytest.raises(DatosInvalidos, match="La forma de pago SRI es obligatoria"):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(forma_pago_sri_id=None))


def test_normalizar_forma_pago_exige_codigo_y_nombre():
    with pytest.raises(DatosInvalidos):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(codigo="   "))
    with pytest.raises(DatosInvalidos):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(nombre=""))


def test_normalizar_forma_pago_limita_longitudes():
    with pytest.raises(DatosInvalidos):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(codigo="X" * 31))
    with pytest.raises(DatosInvalidos):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(nombre="X" * 101))
    with pytest.raises(DatosInvalidos):
        reglas.normalizar(Catalogo.FORMAS_PAGO, _datos(descripcion="X" * 251))


def test_clave_unica_forma_pago_es_el_codigo():
    assert reglas.clave_unica(Catalogo.FORMAS_PAGO, {"codigo": "CH-01", "nombre": "X"}) == {"codigo": "CH-01"}


def test_es_forma_sistema_reconoce_codigos_de_cobros_y_pagos():
    for codigo in ("EFE001", "TRA001", "DEP001", "DBA001", "TDE001"):
        assert reglas.es_forma_sistema(codigo)
    assert reglas.es_forma_sistema(" efe001 ")
    assert not reglas.es_forma_sistema("CHE001")
    assert not reglas.es_forma_sistema(None)
    assert not reglas.es_forma_sistema("")


def test_campos_editables_forma_pago():
    assert reglas.CAMPOS_EDITABLES[Catalogo.FORMAS_PAGO] == (
        "codigo",
        "nombre",
        "descripcion",
        "forma_pago_sri_id",
        "aplica_venta",
        "aplica_compra",
    )


def _actual(**extra):
    base = {"codigo": "EFE001", "nombre": "EFECTIVO", "descripcion": None, "forma_pago_sri_id": 1, "aplica_venta": True, "aplica_compra": True}
    base.update(extra)
    return base


def test_forma_sistema_permite_solo_nombre_y_descripcion():
    nuevos = {**_actual(), "nombre": "CAJA", "descripcion": "NUEVA"}
    assert not reglas.cambia_campos_protegidos_forma_sistema(_actual(), nuevos)


def test_forma_sistema_rechaza_cambio_de_codigo_sri_o_aplicabilidad():
    assert reglas.cambia_campos_protegidos_forma_sistema(_actual(), {**_actual(), "codigo": "EFE002"})
    assert reglas.cambia_campos_protegidos_forma_sistema(_actual(), {**_actual(), "forma_pago_sri_id": 2})
    assert reglas.cambia_campos_protegidos_forma_sistema(_actual(), {**_actual(), "aplica_venta": False})
    assert reglas.cambia_campos_protegidos_forma_sistema(_actual(), {**_actual(), "aplica_compra": False})


def test_forma_sistema_compara_valores_normalizados():
    datos = {"codigo": " efe001 ", "nombre": "x", "descripcion": "", "forma_pago_sri_id": "1", "aplica_venta": True, "aplica_compra": True}
    nuevos = reglas.normalizar(Catalogo.FORMAS_PAGO, datos)
    assert not reglas.cambia_campos_protegidos_forma_sistema(_actual(), nuevos)
