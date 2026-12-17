"""Contrato HTTP del resumen de cartera (Pydantic, solo presentación). Montos como Decimal."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.resumen_cartera.application.views import EstadoCuentaVista, FilaResumen, TotalesResumen
from app.modules.resumen_cartera.domain.estado import CuotaPendienteEC, MovimientoEC
from app.shared.application.paginacion import Pagina


class FilaResumenSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tercero_id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None
    documentos: int
    cuotas: int
    total: Decimal
    pagado: Decimal
    retencion: Decimal | None  # None en clientes
    saldo: Decimal
    por_vencer: Decimal
    vencido_1_30: Decimal
    vencido_31_60: Decimal
    vencido_61_90: Decimal
    vencido_mas_90: Decimal

    @classmethod
    def desde(cls, fila: FilaResumen) -> FilaResumenSchema:
        return cls.model_validate(fila, from_attributes=True)


class TotalesResumenSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    documentos: int
    cuotas: int
    total: Decimal
    pagado: Decimal
    retencion: Decimal | None
    saldo: Decimal
    por_vencer: Decimal
    vencido_1_30: Decimal
    vencido_31_60: Decimal
    vencido_61_90: Decimal
    vencido_mas_90: Decimal

    @classmethod
    def desde(cls, totales: TotalesResumen) -> TotalesResumenSchema:
        return cls.model_validate(totales, from_attributes=True)


class ListadoResumenSchema(BaseModel):
    data: list[FilaResumenSchema]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesResumenSchema

    @classmethod
    def desde(cls, pagina: Pagina[FilaResumen], totales: TotalesResumen) -> ListadoResumenSchema:
        return cls(
            data=[FilaResumenSchema.desde(f) for f in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
            totales=TotalesResumenSchema.desde(totales),
        )


class TerceroEstadoSchema(BaseModel):
    tipo: str
    id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None


class MovimientoSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    tipo: str
    comprobante: str
    detalle: str
    cargo: Decimal
    abono: Decimal
    saldo: Decimal
    documento_tipo: str
    documento_id: int

    @classmethod
    def desde(cls, m: MovimientoEC) -> MovimientoSchema:
        return cls.model_validate(m, from_attributes=True)


class CuotaPendienteSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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

    @classmethod
    def desde(cls, p: CuotaPendienteEC) -> CuotaPendienteSchema:
        return cls.model_validate(p, from_attributes=True)


class EstadoCuentaSchema(BaseModel):
    tercero: TerceroEstadoSchema
    fecha_desde: date | None
    fecha_hasta: date
    generado_en: datetime
    saldo_inicial: Decimal
    cargos: Decimal
    abonos: Decimal
    saldo_final: Decimal
    saldo_pendiente_cuotas: Decimal
    movimientos: list[MovimientoSchema]
    cuotas_pendientes: list[CuotaPendienteSchema]

    @classmethod
    def desde(cls, vista: EstadoCuentaVista) -> EstadoCuentaSchema:
        e = vista.estado
        t = vista.tercero
        return cls(
            tercero=TerceroEstadoSchema(
                tipo=t.tipo, id=t.id, nombre=t.nombre, identificacion=t.identificacion, telefono=t.telefono, correo=t.correo
            ),
            fecha_desde=vista.desde,
            fecha_hasta=vista.hasta,
            generado_en=vista.generado_en,
            saldo_inicial=e.saldo_inicial,
            cargos=e.cargos,
            abonos=e.abonos,
            saldo_final=e.saldo_final,
            saldo_pendiente_cuotas=e.saldo_pendiente_cuotas,
            movimientos=[MovimientoSchema.desde(m) for m in e.movimientos],
            cuotas_pendientes=[CuotaPendienteSchema.desde(p) for p in e.cuotas_pendientes],
        )
