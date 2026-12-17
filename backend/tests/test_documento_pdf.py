import io
from datetime import datetime

from pypdf import PdfReader

from app.shared.infrastructure.pdf.documento import (
    LEYENDA_INTERNO,
    Anulacion,
    Caja,
    Columna,
    Documento,
    Emisor,
    Tabla,
    Tercero,
    Total,
    generar_pdf_documento,
)

CLAVE = "1" * 49


def _documento(filas=2, anulacion=None, leyenda=None, logo=None):
    return Documento(
        emisor=Emisor(nombre="Injoe Demo SA", ruc="1790000000001", direccion_matriz="Av. Principal 1",
                      obligado_contabilidad="SI", logo=logo),
        caja=Caja(
            titulo="comprobante de retención",
            numero="001-001-000000123",
            campos=[("Número de Autorización:", CLAVE), ("Ambiente:", "PRUEBAS (1)")],
            clave_acceso=CLAVE,
        ),
        tercero=Tercero(nombre="Acme S.A.", identificacion="1790000000001", fecha="16/12/2026",
                        direccion="Calle 1", correo="a@a.com"),
        tablas=[
            Tabla(
                titulo="Detalle",
                columnas=[
                    Columna("codigo", "Cod.", 22),
                    Columna("descripcion", "Descripción", 60),
                    Columna("total", "Total", 24, alineacion="derecha"),
                ],
                filas=[{"codigo": f"P{i}", "descripcion": "Producto de prueba", "total": "10.00"}
                       for i in range(filas)],
            ),
        ],
        totales=[Total("SUBTOTAL 15%:", "$10.00"), Total("VALOR TOTAL:", "$11.50", destacado=True)],
        pago_lineas=[("01 - SIN UTILIZACIÓN DEL SISTEMA FINANCIERO", "$11.50")],
        informacion_adicional=[("Correo", "a@a.com")],
        anulacion=anulacion,
        leyenda=leyenda,
        pie="INJOE CONTBILL",
    )


def _texto(datos):
    return "".join(pagina.extract_text() for pagina in PdfReader(io.BytesIO(datos)).pages)


def test_documento_se_genera_con_encabezado_y_totales():
    datos = generar_pdf_documento(_documento())
    assert datos.startswith(b"%PDF")
    texto = _texto(datos)
    assert "INJOE DEMO SA" in texto
    assert "COMPROBANTE DE RETENCIÓN" in texto
    assert "VALOR TOTAL:" in texto
    assert "PÁGINA 1 DE 1" in texto


def test_documento_pagina_cuando_hay_muchas_filas():
    lector = PdfReader(io.BytesIO(generar_pdf_documento(_documento(filas=120))))
    assert len(lector.pages) >= 2
    assert "PÁGINA 2 DE" in _texto(generar_pdf_documento(_documento(filas=120)))


def test_documento_anulado_muestra_motivo_usuario_y_fecha():
    anulacion = Anulacion(motivo="error en cantidades", usuario="admin", fecha=datetime(2026, 12, 16, 9, 5))
    texto = _texto(generar_pdf_documento(_documento(anulacion=anulacion)))
    assert "ANULADO" in texto
    assert "ERROR EN CANTIDADES" in texto
    assert "ADMIN" in texto
    assert "16/12/2026 09:05" in texto


def test_documento_interno_lleva_leyenda():
    texto = _texto(generar_pdf_documento(_documento(leyenda=LEYENDA_INTERNO)))
    assert "DOCUMENTO INTERNO" in texto
    assert "NO VÁLIDO ANTE EL SRI" in texto


def test_documento_con_logo_png_se_genera():
    from PIL import Image as PilImage

    buffer = io.BytesIO()
    PilImage.new("RGB", (60, 30), (41, 160, 245)).save(buffer, format="PNG")
    datos = generar_pdf_documento(_documento(logo=buffer.getvalue()))
    assert datos.startswith(b"%PDF")
