import io
from pathlib import Path

import pytest
from PIL import Image

from app.modules.configuracion.infrastructure.logo_storage import validar_y_normalizar_logo
from app.shared.infrastructure.pdf import logo as modulo_logo


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (20, 10), (41, 160, 245)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_logo_predeterminado_existe_y_es_imagen():
    datos = modulo_logo.logo_o_predeterminado(None)
    assert datos is not None
    assert datos == Path(modulo_logo.LOGO_SISTEMA).read_bytes()


def test_none_y_vacio_devuelven_predeterminado():
    predeterminado = modulo_logo.logo_o_predeterminado(None)
    assert modulo_logo.logo_o_predeterminado(b"") == predeterminado


def test_logo_mayor_a_5_mb_devuelve_predeterminado():
    grande = b"\x00" * (modulo_logo.MAX_BYTES_LOGO + 1)
    assert modulo_logo.logo_o_predeterminado(grande) == modulo_logo.logo_o_predeterminado(None)


def test_logo_de_empresa_devuelve_mismos_bytes():
    contenido = _png()
    assert modulo_logo.logo_o_predeterminado(contenido) == contenido


def test_logo_que_no_es_imagen_devuelve_predeterminado():
    no_imagen = b"esto no es una imagen, es texto plano" * 10
    assert modulo_logo.logo_o_predeterminado(no_imagen) == modulo_logo.logo_o_predeterminado(None)


def test_png_grande_se_reduce_a_1024_px():
    buffer = io.BytesIO()
    Image.new("RGB", (3000, 3000), (10, 20, 30)).save(buffer, format="PNG")
    normalizado = validar_y_normalizar_logo(buffer.getvalue(), "logo.png", "image/png")
    with Image.open(io.BytesIO(normalizado)) as resultado:
        assert max(resultado.size) <= 1024


def test_tiff_disfrazado_de_png_se_rechaza():
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), (1, 2, 3)).save(buffer, format="TIFF")
    with pytest.raises(ValueError):
        validar_y_normalizar_logo(buffer.getvalue(), "logo.png", "image/png")
