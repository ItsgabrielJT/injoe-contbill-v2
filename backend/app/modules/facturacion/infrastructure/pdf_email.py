from __future__ import annotations

import html
import ipaddress
import io
import logging
import socket
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from reportlab.graphics.barcode import code128
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.core.config import settings
from app.modules.facturacion.domain.entities import CONSUMIDOR_FINAL_IDENTIFICACION, CONSUMIDOR_FINAL_NOMBRE, Factura, TipoReceptor
from app.modules.facturacion.infrastructure.ambiente_sri import ambiente_comprobante, etiqueta_ambiente
from app.modules.facturacion.infrastructure.info_adicional import filas_info_adicional
from app.shared.infrastructure.pdf.documento import _LienzoNulo, fila_etiqueta_valor, lineas, recortar

logger = logging.getLogger(__name__)

LOGOS_DIR = Path(__file__).resolve().parents[5] / "frontend" / "public" / "logos"
LOGO_SISTEMA = LOGOS_DIR / "logo_injoe_web.png"
LOGO_BLANCO = LOGOS_DIR / "logo_injoe_white.png"
NOMBRE_SISTEMA = "INJOE CONTBILL"
MAX_LOGO_BYTES = 5 * 1024 * 1024


def _dinero(valor) -> str:
    return f"{float(valor or 0):.2f}"


def _ambiente(factura, empresa) -> str:
    codigo = ambiente_comprobante(factura, empresa)
    return f"{etiqueta_ambiente(codigo)} ({codigo})"


def _validar_url_logo(url: str) -> None:
    partes = urlsplit(url)
    if partes.scheme not in {"http", "https"} or not partes.hostname or partes.username or partes.password:
        raise ValueError("La URL del logo no es válida")

    try:
        direcciones = socket.getaddrinfo(partes.hostname, partes.port or (443 if partes.scheme == "https" else 80))
    except OSError as exc:
        raise ValueError("No se pudo resolver el host del logo") from exc

    for direccion in direcciones:
        ip = ipaddress.ip_address(direccion[4][0])
        if not ip.is_global:
            raise ValueError("La URL del logo debe apuntar a un host público")


class _RedirectSeguroLogo(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validar_url_logo(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _descargar_logo(url: str) -> bytes | None:
    try:
        _validar_url_logo(url)
        solicitud = Request(url, headers={"User-Agent": "INJOE-CONTBILL/1.0"})
        with build_opener(_RedirectSeguroLogo()).open(solicitud, timeout=5) as respuesta:
            tipo = respuesta.headers.get_content_type()
            if not tipo.startswith("image/"):
                return None
            contenido = respuesta.read(MAX_LOGO_BYTES + 1)
        if len(contenido) > MAX_LOGO_BYTES:
            logger.warning("Se omitió el logo remoto por exceder el tamaño permitido")
            return None
        if contenido:
            ImageReader(io.BytesIO(contenido)).getSize()
        return contenido or None
    except Exception:
        logger.warning("No se pudo cargar el logo remoto de la empresa", exc_info=True)
        return None


def _logo(empresa) -> Path | bytes | None:
    ruta = getattr(empresa, "ruta_logo", None)
    if isinstance(ruta, str) and ruta.strip():
        ruta = ruta.strip()
        if urlsplit(ruta).scheme in {"http", "https"}:
            logo_remoto = _descargar_logo(ruta)
            if logo_remoto:
                return logo_remoto
        else:
            ruta_path = Path(ruta)
            candidatos = [ruta_path]
            candidatos.append(settings.logo_storage_path.parent / ruta.lstrip("/"))
            if not ruta_path.is_absolute():
                candidatos.append(Path(__file__).resolve().parents[5] / "frontend" / "public" / ruta.lstrip("/"))
            elif ruta.startswith("/"):
                candidatos.append(Path(__file__).resolve().parents[5] / "frontend" / "public" / ruta.lstrip("/"))
            for path in candidatos:
                try:
                    if path.is_file() and path.stat().st_size > 0:
                        ImageReader(str(path)).getSize()
                        return path
                except Exception:
                    continue

    try:
        if LOGO_SISTEMA.is_file() and LOGO_SISTEMA.stat().st_size > 0:
            ImageReader(str(LOGO_SISTEMA)).getSize()
            return LOGO_SISTEMA
    except Exception:
        logger.warning("No se encontró el logo predeterminado del sistema", exc_info=True)
    return None


def _iva(tipo) -> str:
    valor = getattr(tipo, "value", tipo)
    if valor == "15":
        return "15.00%"
    if valor == "5":
        return "5.00%"
    return "0.00%"


def _barcode(clave: str, max_w: float, alto: float):
    if not clave:
        return None
    probe = code128.Code128(clave, barHeight=alto, barWidth=0.35, humanReadable=0, quiet=0)
    if probe.width <= 0:
        return None
    escala = max_w / probe.width
    return code128.Code128(clave, barHeight=alto, barWidth=0.35 * escala, humanReadable=0, quiet=0)


def generar_pdf_factura(factura: Factura, empresa, punto) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margen = 10 * mm
    contenido = width - 2 * margen
    es_borrador = factura.estado.value == "BORRADOR"
    clave = factura.clave_acceso or factura.numero_autorizacion or ""
    sucursal = getattr(punto, "direccion", None) or empresa.direccion
    caja_izq_w = contenido * 0.49
    caja_der_w = contenido * 0.49
    gap = contenido * 0.02
    caja_h = 82 * mm
    y_top = height - margen

    if factura.tipo_receptor == TipoReceptor.CONSUMIDOR_FINAL:
        nombre, ident, correo, direccion, telefono = CONSUMIDOR_FINAL_NOMBRE, CONSUMIDOR_FINAL_IDENTIFICACION, "", "", ""
    else:
        nombre = factura.cliente_nombres or "-"
        ident = factura.cliente_identificacion or "-"
        correo = factura.cliente_correo or ""
        direccion = factura.cliente_direccion or ""
        telefono = factura.cliente_telefono or ""

    x_izq = margen
    x_der = margen + caja_izq_w + gap
    pdf.rect(x_izq, y_top - caja_h, caja_izq_w, caja_h)
    pdf.rect(x_der, y_top - caja_h, caja_der_w, caja_h)

    logo = _logo(empresa)
    if logo:
        try:
            pdf.drawImage(
                ImageReader(io.BytesIO(logo) if isinstance(logo, bytes) else str(logo)),
                x_izq + 3 * mm,
                y_top - 24 * mm,
                width=42 * mm,
                height=20 * mm,
                preserveAspectRatio=True,
                mask="auto",
            )
        except Exception:
            logger.warning("No se pudo dibujar el logo en el RIDE", exc_info=True)
    # Caja izquierda (emisor): se recolectan las líneas y se corta la última si no caben.
    ancho_emisor = caja_izq_w - 8 * mm
    limite_emisor = y_top - caja_h + 3 * mm
    pendientes: list[tuple[str, float, str, float]] = []  # (fuente, tamaño, línea, salto)
    for linea in lineas(str(empresa.nombre).upper(), ancho_emisor, "Helvetica-Bold", 9):
        pendientes.append(("Helvetica-Bold", 9, linea, 4 * mm))
    for etiqueta, valor in (
        ("Dirección Matriz:", empresa.direccion),
        ("Dirección Sucursal:", sucursal),
        ("Obligado a llevar Contabilidad:", "SI"),
    ):
        for linea in lineas(f"{etiqueta} {valor or ''}", ancho_emisor, "Helvetica", 7):
            pendientes.append(("Helvetica", 7, linea, 3.6 * mm))
    colocadas: list[list] = []  # [fuente, tamaño, línea, y]
    y_emp = y_top - 28 * mm
    for fuente, tamano, linea, salto in pendientes:
        if y_emp < limite_emisor:
            break
        colocadas.append([fuente, tamano, linea, y_emp])
        y_emp -= salto
    if colocadas and len(colocadas) < len(pendientes):
        ultima = colocadas[-1]
        ultima[2] = recortar(ultima[2] + "…", ancho_emisor, ultima[0], ultima[1])
    for fuente, tamano, linea, y_linea in colocadas:
        pdf.setFont(fuente, tamano)
        pdf.drawString(x_izq + 3 * mm, y_linea, linea)

    # Caja derecha: título (baja de 13 a 9 pt si no cabe), filas y código de barras.
    ancho_util_der = caja_der_w - 6 * mm
    titulo = "PROFORMA" if es_borrador else "FACTURA"
    tamano_titulo = 13.0
    while tamano_titulo > 9 and stringWidth(titulo, "Helvetica-Bold", tamano_titulo) > ancho_util_der:
        tamano_titulo -= 0.5
    pdf.setFont("Helvetica-Bold", tamano_titulo)
    pdf.drawCentredString(x_der + caja_der_w / 2, y_top - 7 * mm,
                          recortar(titulo, ancho_util_der, "Helvetica-Bold", tamano_titulo))

    y_info = y_top - 13 * mm
    x_fila = x_der + 3 * mm
    x_valor_min = x_der + 38 * mm
    limite_filas = y_top - caja_h + 24 * mm
    detenido = False

    def fila_der(etiqueta: str, valor: str) -> None:
        nonlocal y_info, detenido
        if detenido:
            return
        argumentos = (x_fila, y_info, etiqueta, valor, ancho_util_der, x_valor_min)
        fin = fila_etiqueta_valor(_LienzoNulo(), *argumentos)
        if fin < limite_filas:  # no bajar hasta la zona de la clave de acceso
            detenido = True
            return
        y_info = fila_etiqueta_valor(pdf, *argumentos)

    fila_der("R.U.C.:", empresa.ruc)
    fila_der("No.:", factura.numero)
    fila_der("Número de Autorización:", clave or "-")
    fila_der(
        "Fecha y Hora de Autorización:",
        factura.fecha_autorizacion.strftime("%d/%m/%Y %H:%M:%S") if factura.fecha_autorizacion else "-",
    )
    fila_der("Ambiente:", _ambiente(factura, empresa))
    fila_der("Emisión:", "NORMAL")

    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(x_der + caja_der_w / 2, max(y_info - 1 * mm, y_top - caja_h + 21 * mm), "Clave de Acceso")
    barcode_w = caja_der_w - 8 * mm
    barcode_h = 13 * mm
    barcode_y = y_top - caja_h + 7 * mm
    if clave and not es_borrador:
        barcode = _barcode(clave, barcode_w, barcode_h)
        if barcode:
            barcode.drawOn(pdf, x_der + 4 * mm + (barcode_w - barcode.width) / 2, barcode_y)
    pdf.setFont("Courier", 5.5)
    pdf.drawCentredString(x_der + caja_der_w / 2, y_top - caja_h + 3.5 * mm, clave or "-")

    y = y_top - caja_h - 4 * mm
    cliente_h = 26 * mm
    pdf.rect(margen, y - cliente_h, contenido, cliente_h)
    borde_mm = contenido / mm - 3  # borde derecho útil, en mm relativos al margen izquierdo

    def campo(x_etiqueta: float, y_mm: float, etiqueta: str, valor: str, x_valor: float,
              fin: float = borde_mm) -> None:
        # Todas las posiciones en mm relativos al margen; fin es el borde derecho útil del valor.
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(margen + x_etiqueta * mm, y - y_mm * mm, etiqueta)
        pdf.setFont("Helvetica", 7)
        pdf.drawString(margen + x_valor * mm, y - y_mm * mm, recortar(valor, (fin - x_valor) * mm, "Helvetica", 7))

    campo(3, 5, "Razón Social / Nombres y Apellidos:", nombre, 62)
    campo(3, 10, "Identificación:", ident, 28, fin=110 - 2)
    pdf.setFont("Helvetica-Bold", 7)
    pdf.drawString(margen + 110 * mm, y - 10 * mm, "Fecha:")
    pdf.setFont("Helvetica", 7)
    pdf.drawString(margen + 122 * mm, y - 10 * mm, factura.fecha_emision.strftime("%d/%m/%Y"))
    pdf.setFont("Helvetica-Bold", 7)
    pdf.drawString(margen + 3 * mm, y - 15 * mm, "Placa / Matrícula:")
    pdf.drawString(margen + 110 * mm, y - 15 * mm, "Guía:")
    campo(3, 20, "Dirección:", direccion or "-", 22)
    campo(3, 25, "Teléfono:", telefono or "-", 20, fin=80 - 2)
    campo(80, 25, "Email:", correo or "-", 92)

    y = y - cliente_h - 4 * mm
    cols = [22, 52, 24, 18, 16, 24, 20, 24]
    headers = ["Cod. Principal", "Descripción", "Unidad Medida", "Cantidad", "IVA", "P. Unitario", "Descuento", "P. Total"]
    # Las columnas se escalan para llenar el ancho útil (suman más que el contenido en su medida original).
    factor = contenido / sum(w * mm for w in cols)
    anchos = [w * mm * factor for w in cols]
    x = margen
    pdf.setFillColorRGB(0.94, 0.94, 0.94)
    pdf.rect(margen, y - 6 * mm, contenido, 6 * mm, fill=1, stroke=1)
    pdf.setFillColorRGB(0, 0, 0)
    pdf.setFont("Helvetica-Bold", 6)
    for header, ancho in zip(headers, anchos, strict=True):
        pdf.drawCentredString(x + ancho / 2, y - 4 * mm, recortar(header, ancho - 1 * mm, "Helvetica-Bold", 6))
        x += ancho
    y -= 10 * mm
    pdf.setFont("Helvetica", 6)
    for item in factura.items:
        if y < 78 * mm:
            pdf.showPage()
            y = height - 20 * mm
            pdf.setFont("Helvetica", 6)  # showPage reinicia el estado gráfico
        valores = [
            item.codigo or "-",
            item.descripcion or "",
            "UNIDAD",
            _dinero(item.cantidad),
            _iva(item.tipo_impuesto),
            _dinero(item.precio_unitario),
            f"{_dinero(item.descuento_porcentaje)}%",
            _dinero(item.total),
        ]
        x = margen
        for i, (valor, ancho) in enumerate(zip(valores, anchos, strict=True)):
            valor = recortar(valor, ancho - 2 * mm, "Helvetica", 6)
            if i >= 3:
                pdf.drawRightString(x + ancho - 1 * mm, y, valor)
            else:
                pdf.drawString(x + 1 * mm, y, valor)
            x += ancho
        y -= 4.2 * mm
    pdf.line(margen, y + 2 * mm, width - margen, y + 2 * mm)

    y -= 6 * mm
    pago_w = 72 * mm
    tot_w = contenido - pago_w - 4 * mm
    tot_h = 68 * mm
    if y - tot_h < margen:
        pdf.showPage()
        y = height - 20 * mm
    pdf.rect(margen, y - tot_h, pago_w, tot_h)
    pdf.rect(margen + pago_w + 4 * mm, y - tot_h, tot_w, tot_h)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margen + 3 * mm, y - 6 * mm, "Forma de pago")
    pdf.setFont("Helvetica", 7)
    forma = " - ".join(part for part in [factura.forma_pago_sri_codigo, factura.forma_pago_nombre] if part) or "-"
    total_pago = f"${_dinero(factura.total)}"
    ancho_total_pago = stringWidth(total_pago, "Helvetica", 7)
    pdf.drawString(margen + 3 * mm, y - 12 * mm,
                   recortar(forma, pago_w - ancho_total_pago - 8 * mm, "Helvetica", 7))
    pdf.drawRightString(margen + pago_w - 3 * mm, y - 12 * mm, total_pago)

    subtotal_sin = factura.subtotal_15 + factura.subtotal_5 + factura.subtotal_0 + factura.subtotal_objeto + factura.subtotal_exento
    filas_tot = [
        ("SUBTOTAL 15%:", factura.subtotal_15),
        ("SUBTOTAL 5%:", factura.subtotal_5),
        ("SUBTOTAL 0%:", factura.subtotal_0),
        ("SUBTOTAL no objeto de IVA:", factura.subtotal_objeto),
        ("SUBTOTAL exento de IVA:", factura.subtotal_exento),
        ("SUBTOTAL sin impuestos:", subtotal_sin),
        ("TOTAL Descuento:", factura.descuento),
        ("ICE:", 0),
        ("IVA 15%:", factura.iva_15),
        ("IVA 5%:", factura.iva_5),
        ("Total Devolución IVA:", 0),
        ("IRBPNR:", 0),
        ("Propina:", 0),
        ("VALOR TOTAL:", factura.total),
        ("VALOR TOTAL SIN SUBSIDIO:", 0),
        ("AHORRO POR SUBSIDIO:", 0),
    ]
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margen + pago_w + 7 * mm, y - 6 * mm, "Resumen de Totales e Impuestos")
    ty = y - 11 * mm
    for etiqueta, valor in filas_tot:
        fuente = "Helvetica-Bold" if etiqueta == "VALOR TOTAL:" else "Helvetica"
        texto_valor = f"${_dinero(valor)}"
        ancho_valor = stringWidth(texto_valor, fuente, 7)
        pdf.setFont(fuente, 7)
        pdf.drawString(margen + pago_w + 7 * mm, ty,
                       recortar(etiqueta, tot_w - ancho_valor - 8 * mm, fuente, 7))
        pdf.drawRightString(width - margen - 4 * mm, ty, texto_valor)
        ty -= 3.3 * mm
    pdf.setFont("Helvetica-Oblique", 6)
    pdf.drawString(margen + pago_w + 7 * mm, y - tot_h + 3 * mm, "(Incluye IVA cuando corresponda)")

    adicionales = filas_info_adicional(factura, empresa, correo, telefono)
    if adicionales:

        def filas_info(lienzo, y_inicio: float) -> float:
            cursor = y_inicio
            for etiqueta, valor in adicionales:
                cursor = fila_etiqueta_valor(lienzo, margen + 3 * mm, cursor, f"{etiqueta}:", str(valor),
                                             contenido - 6 * mm, margen + 40 * mm, salto=4.2 * mm)
            return cursor

        ay = y - tot_h - 6 * mm
        # El alto se mide con el mismo cálculo que al dibujar (valores largos se envuelven).
        altura_filas = -filas_info(_LienzoNulo(), 0.0)
        info_h = 10 * mm + altura_filas
        if ay - info_h < 10 * mm:
            pdf.showPage()
            ay = height - 16 * mm
        pdf.rect(margen, ay - info_h, contenido, info_h)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(margen + 3 * mm, ay - 5 * mm, "Información Adicional")
        filas_info(pdf, ay - 10 * mm)

    pdf.save()
    return buffer.getvalue()


def _logo_correo(empresa) -> tuple[bytes, str] | None:
    logo = _logo(empresa)
    if isinstance(logo, bytes):
        return logo, "png"
    if isinstance(logo, Path) and logo.exists() and logo.stat().st_size > 0:
        return logo.read_bytes(), "png"
    return None


def _cuerpo_texto_factura(factura: Factura, empresa) -> str:
    cliente = factura.cliente_nombres or CONSUMIDOR_FINAL_NOMBRE
    fecha = factura.fecha_emision.strftime("%d/%m/%Y") if factura.fecha_emision else "-"
    clave = factura.clave_acceso or factura.numero_autorizacion or "-"
    return (
        f"Hola {cliente},\n\n"
        f"{NOMBRE_SISTEMA} te comparte la factura {factura.numero}.\n\n"
        f"Emisor: {empresa.nombre} ({empresa.ruc})\n"
        f"Fecha de emisión: {fecha}\n"
        f"Autorización: {clave}\n"
        f"Total: ${_dinero(factura.total)}\n\n"
        "Adjuntamos el comprobante en PDF y XML. Consérvalo; tiene validez tributaria.\n\n"
        f"Atentamente,\n{NOMBRE_SISTEMA}\n"
    )


def _cuerpo_html_factura(factura: Factura, empresa, cid_logo: str | None) -> str:
    cliente = html.escape(factura.cliente_nombres or CONSUMIDOR_FINAL_NOMBRE)
    emisor = html.escape(empresa.nombre or NOMBRE_SISTEMA)
    ruc = html.escape(empresa.ruc or "")
    numero = html.escape(factura.numero)
    fecha = factura.fecha_emision.strftime("%d/%m/%Y") if factura.fecha_emision else "-"
    clave = html.escape(factura.clave_acceso or factura.numero_autorizacion or "-")
    total = _dinero(factura.total)
    logo_html = (
        f'<img src="cid:{cid_logo}" alt="{NOMBRE_SISTEMA}" width="140" style="display:block;max-width:140px;height:auto;margin:0 auto 10px auto;" />'
        if cid_logo
        else ""
    )
    return f"""\
<!doctype html>
<html lang="es">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Factura {numero}</title>
  </head>
  <body style="margin:0;padding:0;background:#111111;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111827;">
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#111111;padding:28px 12px;">
      <tr>
        <td align="center">
          <table role="presentation" cellpadding="0" cellspacing="0" width="600" style="max-width:600px;width:100%;background:#ffffff;border-radius:18px;overflow:hidden;">
            <tr>
              <td style="padding:28px 24px 22px 24px;background:#161616;text-align:center;">
                {logo_html}
                <div style="font-size:13px;letter-spacing:0.16em;text-transform:uppercase;color:#279FF5;font-weight:700;">{NOMBRE_SISTEMA}</div>
                <div style="margin-top:8px;font-size:24px;font-weight:700;color:#ffffff;">Nuevo comprobante electrónico</div>
              </td>
            </tr>
            <tr>
              <td style="padding:28px 24px;">
                <div style="font-size:16px;line-height:24px;color:#111827;">Hola <strong>{cliente}</strong>,</div>
                <div style="margin-top:8px;font-size:14px;line-height:22px;color:#4b5563;">
                  {NOMBRE_SISTEMA} generó tu <strong>factura {numero}</strong>. Aquí tienes el resumen y los archivos adjuntos.
                </div>
                <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin-top:20px;background:#faf7f5;border:1px solid #f3e8e2;border-radius:14px;">
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:11px;color:#9a6b57;text-transform:uppercase;letter-spacing:.08em;">Emisor</div>
                      <div style="margin-top:4px;font-size:16px;font-weight:700;color:#111827;">{emisor}</div>
                      <div style="font-size:13px;color:#6b7280;">RUC: {ruc}</div>
                    </td>
                  </tr>
                  <tr><td style="padding:0 16px;"><div style="height:1px;background:#f3e8e2;"></div></td></tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:11px;color:#9a6b57;text-transform:uppercase;letter-spacing:.08em;">Fecha de emisión</div>
                      <div style="margin-top:4px;font-size:16px;font-weight:600;color:#111827;">{fecha}</div>
                    </td>
                  </tr>
                  <tr><td style="padding:0 16px;"><div style="height:1px;background:#f3e8e2;"></div></td></tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:11px;color:#9a6b57;text-transform:uppercase;letter-spacing:.08em;">No. Autorización</div>
                      <div style="margin-top:4px;font-size:13px;font-family:Menlo,Consolas,monospace;color:#111827;word-break:break-all;">{clave}</div>
                    </td>
                  </tr>
                  <tr><td style="padding:0 16px;"><div style="height:1px;background:#f3e8e2;"></div></td></tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:11px;color:#9a6b57;text-transform:uppercase;letter-spacing:.08em;">Total</div>
                      <div style="margin-top:4px;font-size:26px;font-weight:800;color:#E5673A;">${total}</div>
                    </td>
                  </tr>
                </table>
                <div style="margin-top:22px;background:#fff7ed;border:1px solid #fdba74;border-radius:12px;padding:14px 16px;">
                  <div style="font-size:13px;color:#9a3412;line-height:20px;">
                    <strong>Importante:</strong> adjuntamos el comprobante en PDF y XML. Guárdalos; tienen validez tributaria.
                  </div>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 24px;background:#161616;text-align:center;">
                <div style="font-size:12px;color:#d1d5db;">Enviado automáticamente por <strong style="color:#279FF5;">{NOMBRE_SISTEMA}</strong></div>
                <div style="margin-top:4px;font-size:11px;color:#9ca3af;">Sistema de facturación y contabilidad</div>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
"""


def enviar_correo_factura(factura: Factura, xml: str | None, pdf_bytes: bytes, empresa=None, destino: str | None = None) -> None:
    if not (settings.SMTP_HOST and settings.SMTP_PORT and settings.SMTP_USER and settings.SMTP_PASSWORD):
        logger.warning("SMTP no configurado; se omite el envío de la factura %s", factura.numero)
        return
    destinatario = destino or factura.cliente_correo
    if not destinatario:
        return
    emisor = empresa or type("Empresa", (), {"nombre": NOMBRE_SISTEMA, "ruc": ""})()
    logo = _logo_correo(emisor)
    cid_logo = make_msgid(domain="injoe.contbill")[1:-1] if logo else None
    msg = EmailMessage()
    msg["To"] = destinatario
    msg["Subject"] = f"Factura {factura.numero} · {NOMBRE_SISTEMA}"
    msg["From"] = formataddr((NOMBRE_SISTEMA, settings.SMTP_FROM or settings.SMTP_USER))
    msg.set_content(_cuerpo_texto_factura(factura, emisor))
    msg.add_alternative(_cuerpo_html_factura(factura, emisor, cid_logo), subtype="html")
    if logo and cid_logo:
        data, subtype = logo
        for part in msg.iter_parts():
            if part.get_content_subtype() == "html":
                part.add_related(data, maintype="image", subtype=subtype, cid=cid_logo)
                break
    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=f"{factura.numero}.pdf")
    if xml:
        msg.add_attachment(xml.encode("utf-8"), maintype="application", subtype="xml", filename=f"{factura.clave_acceso or factura.numero}.xml")
    with smtplib.SMTP(settings.SMTP_HOST, int(settings.SMTP_PORT), timeout=30) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(msg)
    logger.info("Factura %s enviada a %s", factura.numero, destinatario)
