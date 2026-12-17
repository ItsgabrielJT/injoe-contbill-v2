"""Exportación de cuentas por pagar (Excel y PDF) con el encabezado común de shared."""

from __future__ import annotations

from app.modules.cuentas_por_pagar.application.dto import FiltrosCuentas
from app.modules.cuentas_por_pagar.application.views import CuotaFila, DatosExportacion
from app.shared.application.paginacion import normalizar_busqueda
from app.shared.infrastructure.exportacion.listado import FormatoListado, generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.pdf.logo import logo_o_predeterminado
from app.shared.infrastructure.reloj import ahora

TITULO = "CUENTAS POR PAGAR"

COLUMNAS: list[ColumnaExportacion] = [
    ColumnaExportacion(clave="nombre", titulo="NOMBRE", ancho=32),
    ColumnaExportacion(clave="telefono", titulo="TELÉFONO", ancho=16),
    ColumnaExportacion(clave="correo", titulo="E-MAIL", ancho=28),
    ColumnaExportacion(clave="tipo_identificacion", titulo="TIPO ID.", ancho=12),
    ColumnaExportacion(clave="identificacion", titulo="IDENTIFICACIÓN", ancho=16),
    ColumnaExportacion(clave="tipo_documento", titulo="TIPO DCTO.", ancho=10),
    ColumnaExportacion(clave="numero_documento", titulo="NÚMERO", ancho=20),
    ColumnaExportacion(clave="fecha_emision", titulo="FECHA EMISIÓN", ancho=14),
    ColumnaExportacion(clave="numero_cuota", titulo="# CUOTA", ancho=9),
    ColumnaExportacion(clave="fecha_vencimiento", titulo="FECHA VENCE", ancho=14),
    ColumnaExportacion(clave="dias", titulo="DÍAS", ancho=8),
    ColumnaExportacion(clave="cartera", titulo="CARTERA", ancho=12),
    ColumnaExportacion(clave="monto", titulo="$ CUOTA", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="pagado", titulo="$ PAGADO", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="retencion", titulo="$ RETENCIÓN", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="saldo", titulo="$ SALDO", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="pendiente", titulo="$ PENDIENTE", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="proveedor_id", titulo="CÓD.", ancho=8),
    ColumnaExportacion(clave="total_documento", titulo="TOTAL DOCTO", ancho=14, numerica=True, moneda=True),
    ColumnaExportacion(clave="estado", titulo="ESTADO", ancho=12),
]


def texto_filtros(filtros: FiltrosCuentas) -> str | None:
    partes: list[str] = []
    busqueda = normalizar_busqueda(filtros.busqueda)
    if busqueda:
        partes.append(f"BÚSQUEDA: {busqueda}")
    if filtros.proveedor_id is not None:
        partes.append(f"PROVEEDOR: {filtros.proveedor_id}")
    if filtros.tipo_documento:
        partes.append(f"TIPO: {filtros.tipo_documento}")
    if filtros.cartera:
        partes.append(f"CARTERA: {filtros.cartera}")
    if filtros.estado:
        partes.append(f"ESTADO: {filtros.estado}")
    if filtros.solo_vencidas:
        partes.append("SOLO VENCIDAS")
    if filtros.emision_desde or filtros.emision_hasta:
        partes.append(f"EMISIÓN: {filtros.emision_desde or '…'} A {filtros.emision_hasta or '…'}")
    if filtros.vence_desde or filtros.vence_hasta:
        partes.append(f"VENCE: {filtros.vence_desde or '…'} A {filtros.vence_hasta or '…'}")
    if filtros.condiciones:
        partes.append(f"FILTRO AVANZADO: {len(filtros.condiciones)} CONDICIÓN(ES)")
    return " · ".join(partes) or None


def _fila(cuota: CuotaFila) -> dict[str, object]:
    return {
        "nombre": cuota.nombre,
        "telefono": cuota.telefono or "",
        "correo": cuota.correo or "",
        "tipo_identificacion": cuota.tipo_identificacion,
        "identificacion": cuota.identificacion,
        "tipo_documento": cuota.tipo_documento,
        "numero_documento": cuota.numero_documento or "",
        "fecha_emision": cuota.fecha_emision,
        "numero_cuota": cuota.numero_cuota,
        "fecha_vencimiento": cuota.fecha_vencimiento,
        "dias": "" if cuota.dias is None else cuota.dias,
        "cartera": cuota.cartera,
        "monto": cuota.monto,
        "pagado": cuota.pagado,
        "retencion": cuota.retencion,
        "saldo": cuota.saldo,
        "pendiente": cuota.pendiente,
        "proveedor_id": cuota.proveedor_id,
        "total_documento": cuota.total_documento,
        "estado": cuota.estado,
    }


def generar_archivo(formato: FormatoListado, datos: DatosExportacion, filtros: FiltrosCuentas) -> tuple[bytes, str]:
    """Bytes del listado y nombre de archivo. Totales de TODO lo filtrado en la fila TOTALES."""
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
        "monto": datos.totales.cuota,
        "pagado": datos.totales.pagado,
        "retencion": datos.totales.retencion,
        "saldo": datos.totales.saldo,
        "pendiente": datos.totales.pendiente,
    }
    contenido = generar_listado(formato, encabezado, COLUMNAS, [_fila(c) for c in datos.filas], totales)
    return contenido, f"cuentas_por_pagar.{formato}"
