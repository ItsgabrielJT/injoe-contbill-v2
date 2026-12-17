from datetime import date

from app.shared.application.paginacion import (
    TAMANIO_PAGINA_MAXIMO,
    Pagina,
    SolicitudPagina,
    normalizar_busqueda,
    parsear_orden,
)
from app.shared.application.trazabilidad import OrigenDocumento, descripcion


def test_descripcion_reverso_completa():
    origen = OrigenDocumento(
        tipo="REVERSO POR ANULACIÓN DE COMPRA",
        id=45,
        numero="001-002-000000045",
        fecha=date(2026, 12, 16),
        tercero_nombre="ACME S.A.",
        usuario_nombre="ADMIN",
        motivo="ERROR EN CANTIDADES",
        etiqueta_tercero="PROVEEDOR",
    )
    assert descripcion(origen) == (
        "REVERSO POR ANULACIÓN DE COMPRA 001-002-000000045 · 16/12/2026 · PROVEEDOR: ACME S.A. "
        "· USUARIO: ADMIN · MOTIVO: ERROR EN CANTIDADES"
    )


def test_descripcion_omite_los_datos_que_faltan():
    origen = OrigenDocumento(tipo="SALIDA POR FACTURA", id=1, numero=None, fecha=None)
    assert descripcion(origen) == "SALIDA POR FACTURA"


def test_normalizar_busqueda():
    assert normalizar_busqueda("ab") is None
    assert normalizar_busqueda("  hola   mundo  ") == "hola mundo"
    assert normalizar_busqueda("uno dos tres cuatro cinco seis") == "uno dos tres cuatro cinco"


def test_solicitud_pagina_acota_tamanio_y_pagina():
    solicitud = SolicitudPagina.de(0, 1000)
    assert solicitud.pagina == 1
    assert solicitud.tamanio == TAMANIO_PAGINA_MAXIMO
    assert SolicitudPagina.de(3, 10).desplazamiento == 20


def test_pagina_calcula_cantidad_de_paginas():
    assert Pagina(elementos=[], total=101, pagina=1, tamanio=25).paginas == 5
    assert Pagina(elementos=[], total=0, pagina=1, tamanio=25).paginas == 0


def test_orden_fuera_de_lista_blanca_usa_el_defecto():
    assert parsear_orden("-total", {"total", "fecha"}, "fecha").campo == "total"
    assert parsear_orden("-total", {"total", "fecha"}, "fecha").descendente is True
    assert parsear_orden("drop", {"total"}, "fecha").campo == "fecha"
    assert parsear_orden(None, {"total"}, "fecha").campo == "fecha"


def test_descripcion_nunca_imprime_el_id_de_usuario():
    origen = OrigenDocumento(tipo="PAGO", id=1, numero="P-1", fecha=None, usuario_id=77)
    assert "77" not in descripcion(origen)
    assert "USUARIO" not in descripcion(origen)
