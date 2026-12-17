"""Reglas puras: teléfono y correo de proveedor, y catálogo DPA sin base de datos."""

import pytest

from app.modules.catalogos.infrastructure import geo_catalog
from app.modules.proveedores.domain.contacto import normalizar_correo, normalizar_telefono
from app.modules.proveedores.domain.exceptions import CorreoInvalido, TelefonoInvalido


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        (None, None),
        ("   ", None),
        ("0991234567", "0991234567"),
        ("+593 99 123 4567", "0991234567"),
        ("022345678", "022345678"),
        ("+593 2 234 5678", "022345678"),
    ],
)
def test_telefono_normalizado(entrada, esperado):
    assert normalizar_telefono(entrada) == esperado


@pytest.mark.parametrize("entrada", ["12", "abc", "1234567890123456"])
def test_telefono_invalido(entrada):
    with pytest.raises(TelefonoInvalido):
        normalizar_telefono(entrada)


def test_correo_en_mayusculas_y_vacio_es_none():
    assert normalizar_correo(" juan@mail.com ") == "JUAN@MAIL.COM"
    assert normalizar_correo("") is None
    assert normalizar_correo(None) is None


def test_correo_invalido():
    with pytest.raises(CorreoInvalido):
        normalizar_correo("sin-arroba.com")


def test_dpa_jerarquia_consistente():
    provincias = geo_catalog.provincias()
    assert len(provincias) == 24
    for provincia in provincias:
        cantones = geo_catalog.cantones(provincia.codigo)
        assert cantones is not None
        for canton in cantones:
            assert canton.codigo.startswith(provincia.codigo) and len(canton.codigo) == 4
            assert geo_catalog.canton(canton.codigo) == canton
            parroquias = geo_catalog.parroquias(canton.codigo)
            assert parroquias is not None
            for parroquia in parroquias:
                assert parroquia.codigo.startswith(canton.codigo) and len(parroquia.codigo) == 6
                assert geo_catalog.parroquia(parroquia.codigo) == parroquia


def test_dpa_codigo_inexistente_devuelve_none():
    assert geo_catalog.cantones("99") is None
    assert geo_catalog.parroquias("9999") is None
    assert geo_catalog.provincia("99") is None
