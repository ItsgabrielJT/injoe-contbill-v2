from pathlib import Path

from app.shared.infrastructure.pdf import logo as modulo_logo


def test_logo_predeterminado_existe_y_es_imagen():
    datos = modulo_logo.obtener_logo(None)
    assert datos is not None
    assert datos == Path(modulo_logo.LOGO_SISTEMA).read_bytes()


def test_ruta_que_escapa_de_la_carpeta_no_se_lee():
    base = modulo_logo.DIRECTORIO_PUBLICO
    assert modulo_logo._ruta_dentro_de(base, "../../../../../../etc/passwd") is None
    assert modulo_logo._ruta_dentro_de(base, "/etc/passwd") is None


def test_url_interna_o_no_http_cae_al_predeterminado():
    predeterminado = modulo_logo.obtener_logo(None)
    assert modulo_logo.obtener_logo("http://127.0.0.1/logo.png") == predeterminado
    assert modulo_logo.obtener_logo("file:///etc/passwd") == predeterminado


def test_ruta_guardada_por_el_sistema_se_resuelve(tmp_path, monkeypatch):
    """configuracion guarda ruta_logo como 'logos/<empresa>/logo.png', relativa a LOGO_STORAGE_DIR.parent."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "LOGO_STORAGE_DIR", str(tmp_path / "logos"))
    destino = tmp_path / "logos" / "7" / "logo.png"
    destino.parent.mkdir(parents=True)
    contenido = Path(modulo_logo.LOGO_SISTEMA).read_bytes()
    destino.write_bytes(contenido)
    assert modulo_logo.obtener_logo("logos/7/logo.png") == contenido
    assert modulo_logo.obtener_logo("../logos/7/logo.png") == modulo_logo.obtener_logo(None)
