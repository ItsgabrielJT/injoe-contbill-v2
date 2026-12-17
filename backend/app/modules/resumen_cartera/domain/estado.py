"""Estado de cuenta de un tercero: movimientos cronológicos, saldo corrido y cuotas pendientes (funciones puras).

Reglas:
- Cargo: cada documento vigente (monto de sus cuotas) en su fecha de emisión.
- Abono: retención de compra (proveedores), pagos a proveedor, notas de crédito de proveedor o cobros de cliente.
- Saldo corrido = saldo inicial (movimientos anteriores a `desde`) + cargo - abono, fila a fila.
- Todo se calcula a la fecha de corte: no entran documentos emitidos ni abonos posteriores a `corte`.
- Las cuotas pendientes se calculan con el saldo a la fecha de corte y su antigüedad a esa misma fecha.
- Cada movimiento lleva `documento_tipo` y `documento_id` para enlazar con su documento de origen.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.modules.resumen_cartera.domain.reglas import ETIQUETA_DOCUMENTO, dias_vencidos, tramo_antiguedad
from app.shared.domain.dinero import CERO

MOV_DOCUMENTO = "DOCUMENTO"
MOV_RETENCION = "RETENCIÓN"
MOV_NOTA_CREDITO = "NOTA DE CRÉDITO"
MOV_PAGO = "PAGO"
MOV_COBRO = "COBRO"

ABONO_PAGO = "PAGO"
ABONO_COBRO = "COBRO"
ABONO_NOTA_CREDITO = "NOTA_CREDITO"

# Código de documento de origen de cada movimiento (para enlazar en la interfaz).
DOC_COMPRA = "COMPRA"
DOC_NOTA_VENTA_COMPRA = "NOTA_VENTA_COMPRA"
DOC_FACTURA = "FACTURA"
DOC_PAGO = "PAGO"
DOC_COBRO = "COBRO"
DOC_NOTA_CREDITO_PROVEEDOR = "NOTA_CREDITO_PROVEEDOR"
DOC_RETENCION = "RETENCION"

_ETIQUETA_ABONO = {ABONO_PAGO: MOV_PAGO, ABONO_COBRO: MOV_COBRO, ABONO_NOTA_CREDITO: MOV_NOTA_CREDITO}
_DOC_POR_TIPO = {"COM": DOC_COMPRA, "NVC": DOC_NOTA_VENTA_COMPRA, "FAC": DOC_FACTURA}
_DOC_POR_ABONO = {ABONO_PAGO: DOC_PAGO, ABONO_COBRO: DOC_COBRO, ABONO_NOTA_CREDITO: DOC_NOTA_CREDITO_PROVEEDOR}
_RANGO = {MOV_DOCUMENTO: 0, MOV_RETENCION: 1, MOV_NOTA_CREDITO: 2, MOV_PAGO: 3, MOV_COBRO: 3}


@dataclass(frozen=True)
class CuotaEC:
    id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal


@dataclass(frozen=True)
class AbonoEC:
    cuota_id: int
    tipo: str  # PAGO | COBRO | NOTA_CREDITO
    fecha: date
    numero: str
    numero_cuota: int
    monto: Decimal
    documento_id: int  # id del pago, cobro o nota de crédito


@dataclass(frozen=True)
class MovimientoEC:
    fecha: date
    tipo: str
    comprobante: str
    detalle: str
    cargo: Decimal
    abono: Decimal
    saldo: Decimal
    documento_tipo: str  # COMPRA | NOTA_VENTA_COMPRA | FACTURA | PAGO | COBRO | NOTA_CREDITO_PROVEEDOR | RETENCION
    documento_id: int


@dataclass(frozen=True)
class CuotaPendienteEC:
    id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal
    pagado: Decimal
    saldo: Decimal
    dias: int | None
    cartera: str


@dataclass(frozen=True)
class EstadoCuentaEC:
    corte: date
    desde: date | None
    saldo_inicial: Decimal
    cargos: Decimal
    abonos: Decimal
    saldo_final: Decimal
    movimientos: list[MovimientoEC]
    cuotas_pendientes: list[CuotaPendienteEC]
    saldo_pendiente_cuotas: Decimal


def _filas_crudas(cuotas: list[CuotaEC], abonos: list[AbonoEC]) -> list[tuple]:
    """(fecha, rango, comprobante, detalle, tipo, cargo, abono, documento_tipo, documento_id); ya filtradas por corte."""
    documentos: dict[tuple[str, int], dict] = {}
    for c in cuotas:
        clave = (c.tipo_documento, c.documento_id)
        doc = documentos.setdefault(
            clave,
            {"fecha": c.fecha_emision, "numero": c.numero_documento or "", "cargo": CERO, "retencion": CERO},
        )
        doc["cargo"] += c.monto
        doc["retencion"] += c.retencion
    filas: list[tuple] = []
    for (tipo_documento, documento_id), doc in documentos.items():
        etiqueta = ETIQUETA_DOCUMENTO.get(tipo_documento, tipo_documento)
        comprobante = f"{etiqueta} {doc['numero']}".strip()
        filas.append(
            (
                doc["fecha"],
                _RANGO[MOV_DOCUMENTO],
                comprobante,
                "",
                MOV_DOCUMENTO,
                doc["cargo"],
                CERO,
                _DOC_POR_TIPO[tipo_documento],
                documento_id,
            )
        )
        if doc["retencion"] > CERO:
            filas.append(
                (
                    doc["fecha"],
                    _RANGO[MOV_RETENCION],
                    comprobante,
                    "RETENCIÓN APLICADA",
                    MOV_RETENCION,
                    CERO,
                    doc["retencion"],
                    DOC_RETENCION,
                    documento_id,
                )
            )
    for a in abonos:
        tipo = _ETIQUETA_ABONO[a.tipo]
        filas.append(
            (
                a.fecha,
                _RANGO[tipo],
                f"{tipo} {a.numero}",
                f"CUOTA {a.numero_cuota}",
                tipo,
                CERO,
                a.monto,
                _DOC_POR_ABONO[a.tipo],
                a.documento_id,
            )
        )
    return filas


def calcular_estado(
    cuotas: list[CuotaEC], abonos: list[AbonoEC], corte: date, desde: date | None = None
) -> EstadoCuentaEC:
    cuotas_v = [c for c in cuotas if c.fecha_emision <= corte]
    abonos_v = [a for a in abonos if a.fecha <= corte]

    filas = sorted(_filas_crudas(cuotas_v, abonos_v), key=lambda f: (f[0], f[1], f[2], f[3]))
    saldo_inicial = CERO
    if desde is not None:
        saldo_inicial = sum((f[5] - f[6] for f in filas if f[0] < desde), CERO)

    movimientos: list[MovimientoEC] = []
    saldo = saldo_inicial
    cargos = CERO
    abonos_total = CERO
    for fecha, _, comprobante, detalle, tipo, cargo, abono, doc_tipo, doc_id in filas:
        if desde is not None and fecha < desde:
            continue
        saldo = saldo + cargo - abono
        cargos += cargo
        abonos_total += abono
        movimientos.append(
            MovimientoEC(
                fecha=fecha,
                tipo=tipo,
                comprobante=comprobante,
                detalle=detalle,
                cargo=cargo,
                abono=abono,
                saldo=saldo,
                documento_tipo=doc_tipo,
                documento_id=doc_id,
            )
        )

    abonado_por_cuota: dict[int, Decimal] = defaultdict(lambda: CERO)
    for a in abonos_v:
        abonado_por_cuota[a.cuota_id] += a.monto

    pendientes: list[CuotaPendienteEC] = []
    for c in cuotas_v:
        abonado = abonado_por_cuota[c.id]
        saldo_cuota = c.monto - c.retencion - abonado
        if saldo_cuota <= CERO:
            continue
        dias = dias_vencidos(saldo_cuota, c.fecha_vencimiento, corte)
        pendientes.append(
            CuotaPendienteEC(
                id=c.id,
                tipo_documento=c.tipo_documento,
                documento_id=c.documento_id,
                numero_documento=c.numero_documento,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                retencion=c.retencion,
                pagado=abonado,
                saldo=saldo_cuota,
                dias=dias,
                cartera=tramo_antiguedad(dias),
            )
        )
    pendientes.sort(key=lambda p: (p.fecha_vencimiento, p.tipo_documento, p.documento_id, p.numero_cuota))

    return EstadoCuentaEC(
        corte=corte,
        desde=desde,
        saldo_inicial=saldo_inicial,
        cargos=cargos,
        abonos=abonos_total,
        saldo_final=saldo,
        movimientos=movimientos,
        cuotas_pendientes=pendientes,
        saldo_pendiente_cuotas=sum((p.saldo for p in pendientes), CERO),
    )
