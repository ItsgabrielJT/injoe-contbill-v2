"""Salidas de notas de crédito de proveedor: PDF (plantilla común) y listados Excel/PDF."""

from __future__ import annotations

from datetime import date, datetime

from app.modules.notas_credito_proveedor.application.ports.repositorios import (
    DatosEmpresa,
    ResumenNc,
    TotalesNc,
)
from app.modules.notas_credito_proveedor.application.use_cases.notas_credito import DetalleNc
from app.shared.domain.dinero import formatear
from app.shared.infrastructure.exportacion.listado import generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.pdf.documento import (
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
from app.shared.infrastructure.pdf.logo import logo_o_predeterminado

_TARIFA = {"15": "15%", "5": "5%", "0": "0%", "no_objeto": "NO OBJETO", "exento_iva": "EXENTO"}
_TIPOS = {"VALORADA": "VALORADA", "DEVOLUCION": "DEVOLUCIÓN"}


def _fecha(valor: date | datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _anulacion(detalle: DetalleNc) -> Anulacion | None:
    r = detalle.registro
    if r.estado != "ANULADA":
        return None
    return Anulacion(
        motivo=r.motivo_anulacion or "",
        usuario=detalle.nombres.usuarios.get(r.anulado_por or -1),
        fecha=r.anulado_en,
    )


def pdf_nota_credito(detalle: DetalleNc, empresa: DatosEmpresa) -> bytes:
    r, n = detalle.registro, detalle.nombres
    filas = [
        {
            "codigo": "",
            "descripcion": i.descripcion,
            "cantidad": formatear(i.cantidad),
            "precio": formatear(i.precio_unitario),
            "descuento": formatear(i.descuento_porcentaje),
            "tarifa": _TARIFA.get(i.tipo_impuesto, ""),
            "total": formatear(i.total),
        }
        for i in r.items
    ]
    subtotal = r.subtotal_15 + r.subtotal_5 + r.subtotal_0 + r.subtotal_objeto + r.subtotal_exento
    documento = Documento(
        emisor=Emisor(
            nombre=empresa.nombre,
            ruc=empresa.ruc,
            direccion_matriz=empresa.direccion,
            logo=logo_o_predeterminado(empresa.logo),
        ),
        caja=Caja(
            titulo="NOTA DE CRÉDITO",
            numero=r.numero,
            campos=[("NÚM. AUTORIZACIÓN", r.numero_autorizacion or ""), ("COMPRA", n.compra_numero or "")],
        ),
        tercero=Tercero(
            nombre=n.proveedor_nombre or "",
            identificacion=n.proveedor_identificacion or "",
            fecha=_fecha(r.fecha_emision),
            etiqueta_nombre="PROVEEDOR:",
        ),
        tablas=[
            Tabla(
                columnas=[
                    Columna("codigo", "CÓDIGO", 22),
                    Columna("descripcion", "DESCRIPCIÓN", 60),
                    Columna("cantidad", "CANT.", 18, "derecha"),
                    Columna("precio", "P. UNIT.", 22, "derecha"),
                    Columna("descuento", "DESC %", 16, "derecha"),
                    Columna("tarifa", "IVA", 16, "centro"),
                    Columna("total", "TOTAL", 24, "derecha"),
                ],
                filas=filas,
            )
        ],
        totales=[
            Total("SUBTOTAL", formatear(subtotal)),
            Total("IVA", formatear(r.iva_15 + r.iva_5)),
            Total("TOTAL", formatear(r.total), destacado=True),
        ],
        pago_titulo="APLICACIÓN",
        pago_lineas=[
            ("TIPO N/C", _TIPOS.get(r.tipo, r.tipo)),
            ("MOTIVO", r.motivo or ""),
        ],
        informacion_adicional=[(k, v) for k, v in (("OBSERVACIÓN", r.observacion),) if v],
        anulacion=_anulacion(detalle),
    )
    return generar_pdf_documento(documento)


COLUMNAS_LISTADO = [
    ColumnaExportacion("numero", "NÚM. N/C PROVEEDOR", 18, ancho_pdf=70),
    ColumnaExportacion("compra_numero", "COMPRA", 18, ancho_pdf=70),
    ColumnaExportacion("proveedor_nombre", "PROVEEDOR", 30, ancho_pdf=110),
    ColumnaExportacion("fecha_emision", "FECHA EMISIÓN", 14, ancho_pdf=60),
    ColumnaExportacion("numero_autorizacion", "NÚM. AUTORIZACIÓN", 16, ancho_pdf=70),
    ColumnaExportacion("tipo", "TIPO N/C", 14, ancho_pdf=60),
    ColumnaExportacion("motivo", "MOTIVO", 24, ancho_pdf=90),
    ColumnaExportacion("subtotal", "SUBTOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("iva", "I.V.A.", 12, numerica=True, moneda=True, ancho_pdf=50),
    ColumnaExportacion("total", "TOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("aplicado", "APLICADO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("por_aplicar", "POR APLICAR", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("estado", "ESTADO", 12, ancho_pdf=55),
]


def fila_listado(r: ResumenNc) -> dict:
    c = r.registro
    return {
        "numero": c.numero,
        "compra_numero": r.compra_numero or "",
        "proveedor_nombre": r.proveedor_nombre,
        "fecha_emision": c.fecha_emision,
        "numero_autorizacion": c.numero_autorizacion or "",
        "tipo": _TIPOS.get(c.tipo, c.tipo),
        "motivo": c.motivo or "",
        "subtotal": c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento,
        "iva": c.iva_15 + c.iva_5,
        "total": c.total,
        "aplicado": r.aplicado,
        "por_aplicar": r.por_aplicar,
        "estado": c.estado,
    }


def exportar_listado(
    formato: str,
    filas: list[ResumenNc],
    totales: TotalesNc,
    empresa: DatosEmpresa,
    usuario: str | None,
    filtros: str | None,
) -> bytes:
    encabezado = EncabezadoListado(
        titulo="NOTAS DE CRÉDITO PROVEEDOR", empresa=empresa.nombre, ruc=empresa.ruc, usuario=usuario, filtros=filtros
    )
    fila_totales = {
        "subtotal": totales.subtotal,
        "iva": totales.iva,
        "total": totales.total,
        "aplicado": totales.aplicado,
        "por_aplicar": totales.por_aplicar,
    }
    return generar_listado(
        formato,  # type: ignore[arg-type]
        encabezado,
        COLUMNAS_LISTADO,
        [fila_listado(f) for f in filas],
        fila_totales,
    )


__all__ = ["COLUMNAS_LISTADO", "exportar_listado", "fila_listado", "pdf_nota_credito"]
