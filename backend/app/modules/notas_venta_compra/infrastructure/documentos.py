"""Salidas de notas de venta en compras: PDF (plantilla común) y listados Excel/PDF."""

from __future__ import annotations

from datetime import date, datetime

from app.modules.notas_venta_compra.application.ports.repositorios import (
    DatosEmpresa,
    ResumenNota,
    TotalesNotas,
)
from app.modules.notas_venta_compra.application.use_cases.notas import DetalleNota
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


def _fecha(valor: date | datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _anulacion(detalle: DetalleNota) -> Anulacion | None:
    r = detalle.registro
    if r.estado != "ANULADA":
        return None
    return Anulacion(
        motivo=r.motivo_anulacion or "",
        usuario=detalle.nombres.usuarios.get(r.anulado_por or -1),
        fecha=r.anulado_en,
    )


def pdf_nota(detalle: DetalleNota, empresa: DatosEmpresa) -> bytes:
    r, n = detalle.registro, detalle.nombres
    filas = [
        {
            "codigo": i.codigo or "",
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
            titulo="NOTA DE VENTA",
            numero=r.numero_nota,
            campos=[("NÚM. AUTORIZACIÓN", r.numero_autorizacion or ""), ("FECHA AUTORIZA SRI", _fecha(r.fecha_autorizacion_sri))],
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
        pago_titulo="FORMA DE PAGO",
        pago_lineas=[
            ("TIPO DE CRÉDITO", (n.tipo_credito_nombre or "CONTADO").upper()),
            ("FECHA DE PAGO", _fecha(r.fecha_pago)),
        ],
        informacion_adicional=[(k, v) for k, v in (("NOTAS", r.notas),) if v],
        anulacion=_anulacion(detalle),
    )
    return generar_pdf_documento(documento)


COLUMNAS_LISTADO = [
    ColumnaExportacion("numero_nota", "NÚMERO", 18, ancho_pdf=70),
    ColumnaExportacion("fecha_emision", "FECHA EMISIÓN", 14, ancho_pdf=60),
    ColumnaExportacion("fecha_vencimiento", "FECHA VENC.", 14, ancho_pdf=60),
    ColumnaExportacion("proveedor_nombre", "PROVEEDOR", 30, ancho_pdf=110),
    ColumnaExportacion("autorizacion", "AUTORIZACIÓN", 16, ancho_pdf=70),
    ColumnaExportacion("subtotal", "SUBTOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("descuento", "DESCUENTO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("total", "TOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("saldo", "SALDO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("estado", "ESTADO", 12, ancho_pdf=55),
    ColumnaExportacion("stock", "STOCK", 12, ancho_pdf=55),
]


def fila_listado(r: ResumenNota) -> dict:
    c = r.registro
    return {
        "numero_nota": c.numero_nota,
        "fecha_emision": c.fecha_emision,
        "fecha_vencimiento": c.fecha_vencimiento,
        "proveedor_nombre": r.proveedor_nombre,
        "autorizacion": c.numero_autorizacion or "",
        "subtotal": c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento,
        "descuento": c.descuento,
        "total": c.total,
        "saldo": r.saldo,
        "estado": c.estado,
        "stock": r.stock,
    }


def exportar_listado(
    formato: str,
    filas: list[ResumenNota],
    totales: TotalesNotas,
    empresa: DatosEmpresa,
    usuario: str | None,
    filtros: str | None,
) -> bytes:
    encabezado = EncabezadoListado(
        titulo="NOTAS DE VENTA COMPRAS", empresa=empresa.nombre, ruc=empresa.ruc, usuario=usuario, filtros=filtros
    )
    fila_totales = {
        "subtotal": totales.subtotal,
        "total": totales.total,
        "saldo": totales.saldo,
    }
    return generar_listado(
        formato,  # type: ignore[arg-type]
        encabezado,
        COLUMNAS_LISTADO,
        [fila_listado(f) for f in filas],
        fila_totales,
    )


__all__ = ["COLUMNAS_LISTADO", "exportar_listado", "fila_listado", "pdf_nota"]
