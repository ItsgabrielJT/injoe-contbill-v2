"""Salidas de compras: PDF de compra y de retención (plantilla común) y listados Excel/PDF."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.modules.compras.application.ports.repositorios import DatosEmpresa, NombresCompra, ResumenCompra, TotalesCompras
from app.modules.compras.application.use_cases.compras import DetalleCompra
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

LEYENDA_INTERNO = "DOCUMENTO INTERNO - NO VÁLIDO ANTE EL SRI"
_TARIFA = {"15": "15%", "5": "5%", "0": "0%", "no_objeto": "NO OBJETO", "exento_iva": "EXENTO"}


def _fecha(valor: date | datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _anulacion(detalle: DetalleCompra) -> Anulacion | None:
    r = detalle.registro
    if r.estado != "ANULADA":
        return None
    return Anulacion(
        motivo=r.motivo_anulacion or "",
        usuario=detalle.nombres.usuarios.get(r.anulado_por or -1),
        fecha=r.anulado_en,
    )


def pdf_compra(detalle: DetalleCompra, empresa: DatosEmpresa) -> bytes:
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
            titulo="COMPRA",
            numero=r.numero_documento,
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
        informacion_adicional=[(k, v) for k, v in (("NOTAS", r.notas), ("TÉRMINOS", r.terminos)) if v],
        anulacion=_anulacion(detalle),
    )
    return generar_pdf_documento(documento)


def pdf_retencion(detalle: DetalleCompra, empresa: DatosEmpresa) -> bytes:
    r, n = detalle.registro, detalle.nombres
    filas = []
    for ret in r.retenciones:
        tipo, codigo, nombre = n.tipos_retencion.get(ret.tipo_retencion_id, ("", "", ""))
        filas.append({
            "tipo": tipo,
            "codigo": codigo,
            "nombre": nombre,
            "base": formatear(ret.base_imponible),
            "porcentaje": formatear(ret.porcentaje),
            "valor": formatear(ret.valor_retenido),
        })
    total_retenido = sum((ret.valor_retenido for ret in r.retenciones), Decimal("0"))
    documento = Documento(
        emisor=Emisor(
            nombre=empresa.nombre,
            ruc=empresa.ruc,
            direccion_matriz=empresa.direccion,
            logo=logo_o_predeterminado(empresa.logo),
        ),
        caja=Caja(titulo="RETENCIÓN EN COMPRA", numero=r.numero_documento),
        tercero=Tercero(
            nombre=n.proveedor_nombre or "",
            identificacion=n.proveedor_identificacion or "",
            fecha=_fecha(r.fecha_emision),
            etiqueta_nombre="PROVEEDOR:",
        ),
        tablas=[
            Tabla(
                columnas=[
                    Columna("tipo", "TIPO", 24),
                    Columna("codigo", "CÓDIGO SRI", 26),
                    Columna("nombre", "CONCEPTO", 54),
                    Columna("base", "BASE IMPONIBLE", 32, "derecha"),
                    Columna("porcentaje", "%", 16, "derecha"),
                    Columna("valor", "VALOR RETENIDO", 28, "derecha"),
                ],
                filas=filas,
            )
        ],
        totales=[Total("TOTAL RETENIDO", formatear(total_retenido), destacado=True)],
        leyenda=LEYENDA_INTERNO,
        anulacion=_anulacion(detalle),
    )
    return generar_pdf_documento(documento)


COLUMNAS_LISTADO = [
    ColumnaExportacion("numero_documento", "NÚM. DOCUMENTO", 18, ancho_pdf=70),
    ColumnaExportacion("proveedor_nombre", "PROVEEDOR", 30, ancho_pdf=110),
    ColumnaExportacion("proveedor_identificacion", "IDENTIFICACIÓN", 16, ancho_pdf=65),
    ColumnaExportacion("fecha_emision", "FECHA EMISIÓN", 14, ancho_pdf=60),
    ColumnaExportacion("fecha_autorizacion_sri", "FECHA AUTORIZA SRI", 16, ancho_pdf=70),
    ColumnaExportacion("tipo_compra", "TIPO COMPRA", 14, ancho_pdf=60),
    ColumnaExportacion("tipo_credito_nombre", "TIPO CRÉDITO", 16, ancho_pdf=60),
    ColumnaExportacion("subtotal", "SUBTOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("imponible", "IMPONIBLE", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("imponible_0", "IMPONIBLE 0%", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("porcentaje", "%", 8, ancho_pdf=35),
    ColumnaExportacion("iva", "I.V.A.", 12, numerica=True, moneda=True, ancho_pdf=50),
    ColumnaExportacion("total", "TOTAL", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("pagado", "PAGADO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("retencion", "RETENCIÓN", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("saldo", "SALDO", 14, numerica=True, moneda=True, ancho_pdf=55),
    ColumnaExportacion("estado", "ESTADO", 12, ancho_pdf=55),
]


def fila_listado(r: ResumenCompra) -> dict:
    c = r.registro
    return {
        "numero_documento": c.numero_documento,
        "proveedor_nombre": r.proveedor_nombre,
        "proveedor_identificacion": r.proveedor_identificacion,
        "fecha_emision": c.fecha_emision,
        "fecha_autorizacion_sri": c.fecha_autorizacion_sri.date() if c.fecha_autorizacion_sri else None,
        "tipo_compra": r.sustento_codigo or "",
        "tipo_credito_nombre": r.tipo_credito_nombre or "",
        "subtotal": c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento,
        "imponible": c.subtotal_15 + c.subtotal_5,
        "imponible_0": c.subtotal_0,
        "porcentaje": r.porcentaje,
        "iva": c.iva_15 + c.iva_5,
        "total": c.total,
        "pagado": r.pagado,
        "retencion": r.retencion,
        "saldo": r.saldo,
        "estado": c.estado,
    }


def exportar_listado(
    formato: str,
    filas: list[ResumenCompra],
    totales: TotalesCompras,
    empresa: DatosEmpresa,
    usuario: str | None,
    filtros: str | None,
) -> bytes:
    encabezado = EncabezadoListado(
        titulo="COMPRAS", empresa=empresa.nombre, ruc=empresa.ruc, usuario=usuario, filtros=filtros
    )
    fila_totales = {
        "subtotal": totales.subtotal,
        "imponible": totales.imponible,
        "imponible_0": totales.imponible_0,
        "iva": totales.iva,
        "total": totales.total,
        "pagado": totales.pagado,
        "retencion": totales.retencion,
        "saldo": totales.saldo,
    }
    return generar_listado(
        formato,  # type: ignore[arg-type]
        encabezado,
        COLUMNAS_LISTADO,
        [fila_listado(f) for f in filas],
        fila_totales,
    )


__all__ = [
    "COLUMNAS_LISTADO",
    "LEYENDA_INTERNO",
    "NombresCompra",
    "exportar_listado",
    "fila_listado",
    "pdf_compra",
    "pdf_retencion",
]
