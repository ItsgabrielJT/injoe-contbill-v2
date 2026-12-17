"""Salidas de cobros: comprobante PDF (plantilla común de documentos) y listado Excel/PDF (kit de shared)."""

from __future__ import annotations

from datetime import date, datetime

from app.modules.cobros.application.dto import FiltrosCobros
from app.modules.cobros.application.views import CobroFila, DatosExportacionCobros, DetalleCobro
from app.modules.cobros.domain import reglas
from app.shared.domain.dinero import formatear
from app.shared.infrastructure.exportacion.listado import FormatoListado, generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.pdf.documento import Anulacion, Caja, Columna, Documento, Emisor, Tabla, Tercero, Total, generar_pdf_documento
from app.shared.infrastructure.pdf.logo import logo_o_predeterminado
from app.shared.infrastructure.reloj import ahora

TITULO = "COBROS A CLIENTES"


def _fecha(valor: date | datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def pdf_comprobante(detalle: DetalleCobro, empresa: tuple[str, str | None, str | None, bytes | None]) -> bytes:
    nombre, ruc, direccion, logo = empresa
    anulacion = None
    if detalle.anulacion is not None:
        anulacion = Anulacion(motivo=detalle.anulacion.motivo, usuario=detalle.anulacion.usuario, fecha=detalle.anulacion.fecha)
    filas = [
        {
            "documento": f"{'FACTURA' if c.tipo_documento == 'FAC' else c.tipo_documento} {c.numero_documento or ''}".strip(),
            "cuota": str(c.numero_cuota),
            "vence": _fecha(c.fecha_vencimiento),
            "monto": formatear(c.monto),
        }
        for c in detalle.cuotas
    ]
    documento = Documento(
        emisor=Emisor(nombre=nombre, ruc=ruc or "", direccion_matriz=direccion or "", logo=logo_o_predeterminado(logo)),
        caja=Caja(
            titulo="COMPROBANTE DE COBRO",
            numero=reglas.numero_texto(detalle.numero),
            campos=[("ESTADO", detalle.estado), ("FECHA DE COBRO", _fecha(detalle.fecha))],
        ),
        tercero=Tercero(
            nombre=detalle.cliente_nombre or "",
            identificacion=detalle.identificacion or "",
            fecha=_fecha(detalle.fecha),
            etiqueta_nombre="CLIENTE:",
        ),
        tablas=[
            Tabla(
                columnas=[
                    Columna("documento", "DOCUMENTO", 60),
                    Columna("cuota", "# CUOTA", 18, "centro"),
                    Columna("vence", "VENCE", 24, "centro"),
                    Columna("monto", "APLICADO", 32, "derecha"),
                ],
                filas=filas,
            )
        ],
        totales=[Total("TOTAL", formatear(detalle.total), destacado=True)],
        pago_titulo="FORMA DE COBRO",
        pago_lineas=[
            (
                f.forma_nombre,
                " · ".join(p for p in (formatear(f.monto, "$"), f.numero_documento, f.banco_nombre or "", f.numero_cuenta or "") if p),
            )
            for f in detalle.formas
        ],
        informacion_adicional=[(k, v) for k, v in (("DESCRIPCIÓN", detalle.descripcion),) if v],
        anulacion=anulacion,
    )
    return generar_pdf_documento(documento)


COLUMNAS_LISTADO = [
    ColumnaExportacion("numero", "NÚMERO", 10, ancho_pdf=40),
    ColumnaExportacion("numero_cobro", "NÚM. COBRO", 10, ancho_pdf=40),
    ColumnaExportacion("cliente_nombre", "CLIENTE", 30, ancho_pdf=110),
    ColumnaExportacion("identificacion", "IDENTIFICACIÓN", 16, ancho_pdf=65),
    ColumnaExportacion("cliente_id", "CÓD.", 8, ancho_pdf=35),
    ColumnaExportacion("correo", "EMAIL", 26, ancho_pdf=90),
    ColumnaExportacion("fecha", "FECHA", 12, ancho_pdf=55),
    ColumnaExportacion("estado", "ESTADO", 12, ancho_pdf=55),
    ColumnaExportacion("documentos", "VENTAS", 36, ancho_pdf=120),
    ColumnaExportacion("formas", "FORMAS DE COBRO", 36, ancho_pdf=120),
    ColumnaExportacion("cobro", "$ COBRO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("retencion", "$ RETENCIONES", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("total", "$ TOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("usuario_ingreso", "USUARIO INGRESO", 16, ancho_pdf=65),
    ColumnaExportacion("usuario_procesa", "USUARIO PROCESA", 16, ancho_pdf=65),
    ColumnaExportacion("fecha_ingreso", "FECHA INGRESO", 16, ancho_pdf=65),
    ColumnaExportacion("fecha_procesa", "FECHA PROCESA", 16, ancho_pdf=65),
    ColumnaExportacion("referencia", "REFERENCIA", 30, ancho_pdf=110),
]


def _fecha_hora(valor: datetime | None) -> str:
    return "" if valor is None else valor.strftime("%d/%m/%Y %H:%M")


def fila_listado(f: CobroFila) -> dict[str, object]:
    return {
        "numero": f.numero,
        "numero_cobro": f.numero,
        "cliente_nombre": f.cliente_nombre,
        "identificacion": f.identificacion,
        "cliente_id": f.cliente_id,
        "correo": f.correo or "",
        "fecha": f.fecha,
        "estado": f.estado,
        "documentos": f.documentos,
        "formas": f.formas,
        "cobro": f.total,
        "retencion": 0,
        "total": f.total,
        "usuario_ingreso": f.creado_por or "",
        "usuario_procesa": f.procesado_por or "",
        "fecha_ingreso": _fecha_hora(f.creado_en),
        "fecha_procesa": _fecha_hora(f.procesado_en),
        "referencia": f.descripcion or "",
    }


def texto_filtros(filtros: FiltrosCobros) -> str | None:
    partes: list[str] = []
    if filtros.busqueda:
        partes.append(f"BÚSQUEDA: {filtros.busqueda}")
    if filtros.estado:
        partes.append(f"ESTADO: {filtros.estado}")
    if filtros.cliente_id is not None:
        partes.append(f"CLIENTE: {filtros.cliente_id}")
    if filtros.fecha_desde or filtros.fecha_hasta:
        partes.append(f"FECHA: {_fecha(filtros.fecha_desde) or '…'} A {_fecha(filtros.fecha_hasta) or '…'}")
    if filtros.condiciones:
        partes.append(f"FILTRO AVANZADO: {len(filtros.condiciones)} CONDICIÓN(ES)")
    return " · ".join(partes) or None


def generar_archivo(formato: FormatoListado, datos: DatosExportacionCobros, filtros: FiltrosCobros) -> tuple[bytes, str]:
    encabezado = EncabezadoListado(
        titulo=TITULO,
        empresa=datos.empresa,
        ruc=datos.ruc,
        usuario=datos.usuario,
        filtros=texto_filtros(filtros),
        generado_en=ahora(),
        logo=logo_o_predeterminado(datos.logo),
    )
    totales = {
        "cobro": datos.totales.pagado,
        "retencion": datos.totales.retencion,
        "total": datos.totales.total,
    }
    contenido = generar_listado(formato, encabezado, COLUMNAS_LISTADO, [fila_listado(f) for f in datos.filas], totales)
    return contenido, f"cobros_clientes.{formato}"
