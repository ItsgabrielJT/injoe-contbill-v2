"""Salidas del resumen de cartera: listados Excel/PDF (kit de shared) y estado de cuenta PDF (plantilla de documentos)."""

from __future__ import annotations

from datetime import date, datetime

from app.modules.resumen_cartera.application.dto import FiltrosResumen
from app.modules.resumen_cartera.application.views import DatosExportacionResumen, EstadoCuentaVista, FilaResumen
from app.modules.resumen_cartera.domain import reglas
from app.shared.application.paginacion import normalizar_busqueda
from app.shared.domain.dinero import formatear
from app.shared.infrastructure.exportacion.listado import FormatoListado, generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.pdf.documento import (
    Caja,
    Columna,
    Documento,
    Emisor,
    Tabla,
    Tercero,
    Total,
    generar_pdf_documento,
)
from app.shared.infrastructure.pdf.logo import logo_o_predeterminado
from app.shared.infrastructure.reloj import ahora

ETIQUETA_CARTERA = {
    reglas.TRAMO_POR_VENCER: "POR VENCER",
    reglas.TRAMO_1_30: "VENCIDO 1-30",
    reglas.TRAMO_31_60: "VENCIDO 31-60",
    reglas.TRAMO_61_90: "VENCIDO 61-90",
    reglas.TRAMO_MAS_90: "VENCIDO +90",
}


def _titulo(tipo: str) -> str:
    return "RESUMEN CARTERA PROVEEDORES" if tipo == reglas.TIPO_PROVEEDOR else "RESUMEN CARTERA CLIENTES"


def _fecha(valor: date | datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _columnas(tipo: str) -> list[ColumnaExportacion]:
    columnas = [
        ColumnaExportacion(clave="nombre", titulo="NOMBRE", ancho=34),
        ColumnaExportacion(clave="identificacion", titulo="IDENTIFICACIÓN", ancho=16),
        ColumnaExportacion(clave="telefono", titulo="TELÉFONO", ancho=16),
        ColumnaExportacion(clave="correo", titulo="E-MAIL", ancho=28),
        ColumnaExportacion(clave="documentos", titulo="# DOCUMENTOS", ancho=13),
        ColumnaExportacion(clave="cuotas", titulo="# CUOTAS", ancho=10),
        ColumnaExportacion(clave="total", titulo="TOTAL", ancho=14, numerica=True, moneda=True),
        ColumnaExportacion(clave="pagado", titulo="PAGADO", ancho=14, numerica=True, moneda=True),
    ]
    if tipo == reglas.TIPO_PROVEEDOR:
        columnas.append(ColumnaExportacion(clave="retencion", titulo="RETENCIÓN", ancho=14, numerica=True, moneda=True))
    columnas.extend(
        [
            ColumnaExportacion(clave="saldo", titulo="SALDO", ancho=14, numerica=True, moneda=True),
            ColumnaExportacion(clave="por_vencer", titulo="POR VENCER", ancho=14, numerica=True, moneda=True),
            ColumnaExportacion(clave="vencido_1_30", titulo="VENCIDO 1-30", ancho=14, numerica=True, moneda=True),
            ColumnaExportacion(clave="vencido_31_60", titulo="VENCIDO 31-60", ancho=14, numerica=True, moneda=True),
            ColumnaExportacion(clave="vencido_61_90", titulo="VENCIDO 61-90", ancho=14, numerica=True, moneda=True),
            ColumnaExportacion(clave="vencido_mas_90", titulo="VENCIDO +90", ancho=14, numerica=True, moneda=True),
        ]
    )
    return columnas


def _texto_filtros(filtros: FiltrosResumen, corte: date) -> str:
    partes: list[str] = [f"FECHA DE CORTE: {_fecha(corte)}"]
    busqueda = normalizar_busqueda(filtros.busqueda)
    if busqueda:
        partes.append(f"BÚSQUEDA: {busqueda}")
    if filtros.solo_con_saldo:
        partes.append("SOLO CON SALDO")
    if filtros.condiciones:
        partes.append(f"FILTRO AVANZADO: {len(filtros.condiciones)} CONDICIÓN(ES)")
    return " · ".join(partes)


def _fila(f: FilaResumen, tipo: str) -> dict[str, object]:
    fila: dict[str, object] = {
        "nombre": f.nombre,
        "identificacion": f.identificacion,
        "telefono": f.telefono or "",
        "correo": f.correo or "",
        "documentos": f.documentos,
        "cuotas": f.cuotas,
        "total": f.total,
        "pagado": f.pagado,
        "saldo": f.saldo,
        "por_vencer": f.por_vencer,
        "vencido_1_30": f.vencido_1_30,
        "vencido_31_60": f.vencido_31_60,
        "vencido_61_90": f.vencido_61_90,
        "vencido_mas_90": f.vencido_mas_90,
    }
    if tipo == reglas.TIPO_PROVEEDOR:
        fila["retencion"] = f.retencion
    return fila


def generar_listado_archivo(
    formato: FormatoListado,
    tipo: str,
    datos: DatosExportacionResumen,
    filtros: FiltrosResumen,
    corte: date,
) -> tuple[bytes, str]:
    encabezado = EncabezadoListado(
        titulo=_titulo(tipo),
        empresa=datos.empresa,
        ruc=datos.ruc,
        usuario=datos.usuario,
        filtros=_texto_filtros(filtros, corte),
        generado_en=ahora(),
        logo=logo_o_predeterminado(datos.logo),
    )
    t = datos.totales
    totales: dict[str, object] = {
        "total": t.total,
        "pagado": t.pagado,
        "saldo": t.saldo,
        "por_vencer": t.por_vencer,
        "vencido_1_30": t.vencido_1_30,
        "vencido_31_60": t.vencido_31_60,
        "vencido_61_90": t.vencido_61_90,
        "vencido_mas_90": t.vencido_mas_90,
    }
    if tipo == reglas.TIPO_PROVEEDOR:
        totales["retencion"] = t.retencion
    nombre_tipo = "proveedores" if tipo == reglas.TIPO_PROVEEDOR else "clientes"
    contenido = generar_listado(
        formato,
        encabezado,
        _columnas(tipo),
        [_fila(f, tipo) for f in datos.filas],
        totales,
    )
    return contenido, f"resumen_cartera_{nombre_tipo}.{formato}"


def pdf_estado_cuenta(vista: EstadoCuentaVista) -> bytes:
    """Estado de cuenta con la plantilla común de documentos (encabezado con logo y empresa)."""
    estado = vista.estado
    tercero = vista.tercero
    es_proveedor = tercero.tipo == reglas.TIPO_PROVEEDOR
    movimientos = [
        {
            "fecha": _fecha(m.fecha),
            "tipo": m.tipo,
            "comprobante": m.comprobante,
            "detalle": m.detalle,
            "cargo": formatear(m.cargo) if m.cargo else "",
            "abono": formatear(m.abono) if m.abono else "",
            "saldo": formatear(m.saldo),
        }
        for m in estado.movimientos
    ]
    pendientes = [
        {
            "documento": f"{reglas.ETIQUETA_DOCUMENTO.get(p.tipo_documento, p.tipo_documento)} {p.numero_documento or ''}".strip(),
            "cuota": str(p.numero_cuota),
            "vence": _fecha(p.fecha_vencimiento),
            "antiguedad": ETIQUETA_CARTERA.get(p.cartera, p.cartera),
            "monto": formatear(p.monto),
            "saldo": formatear(p.saldo),
        }
        for p in estado.cuotas_pendientes
    ]
    documento = Documento(
        emisor=Emisor(
            nombre=vista.empresa,
            ruc=vista.ruc or "",
            direccion_matriz=vista.direccion or "",
            logo=logo_o_predeterminado(vista.logo),
        ),
        caja=Caja(
            titulo="ESTADO DE CUENTA",
            numero=_fecha(vista.hasta),
            campos=[
                ("DESDE", _fecha(vista.desde) or "INICIO"),
                ("TIPO", "PROVEEDOR" if es_proveedor else "CLIENTE"),
            ],
        ),
        tercero=Tercero(
            nombre=tercero.nombre,
            identificacion=tercero.identificacion,
            fecha=_fecha(vista.generado_en),
            etiqueta_nombre="PROVEEDOR:" if es_proveedor else "CLIENTE:",
            telefono=tercero.telefono or "",
            correo=tercero.correo or "",
        ),
        tablas=[
            Tabla(
                titulo="MOVIMIENTOS",
                columnas=[
                    Columna("fecha", "FECHA", 20, "centro"),
                    Columna("tipo", "TIPO", 26),
                    Columna("comprobante", "COMPROBANTE", 46),
                    Columna("detalle", "DETALLE", 26),
                    Columna("cargo", "CARGO", 22, "derecha"),
                    Columna("abono", "ABONO", 22, "derecha"),
                    Columna("saldo", "SALDO", 24, "derecha"),
                ],
                filas=movimientos,
            ),
            Tabla(
                titulo="CUOTAS PENDIENTES",
                columnas=[
                    Columna("documento", "DOCUMENTO", 48),
                    Columna("cuota", "# CUOTA", 16, "centro"),
                    Columna("vence", "VENCE", 22, "centro"),
                    Columna("antiguedad", "ANTIGÜEDAD", 26, "centro"),
                    Columna("monto", "MONTO", 22, "derecha"),
                    Columna("saldo", "SALDO", 24, "derecha"),
                ],
                filas=pendientes,
            ),
        ],
        totales=[
            Total("SALDO INICIAL", formatear(estado.saldo_inicial, "$")),
            Total("CARGOS", formatear(estado.cargos, "$")),
            Total("ABONOS", formatear(estado.abonos, "$")),
            Total("SALDO FINAL", formatear(estado.saldo_final, "$"), destacado=True),
        ],
    )
    return generar_pdf_documento(documento)
