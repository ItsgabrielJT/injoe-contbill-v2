"""Contrato HTTP de cuentas por cobrar (Pydantic, solo presentación). Montos como Decimal (texto con 2 decimales)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.cuentas_por_cobrar.application.dto import CambioCronograma
from app.modules.cuentas_por_cobrar.application.views import (
    CambioFila,
    CobroAplicado,
    CuotaFila,
    DocumentoDetalle,
    FilaAuditoria,
    ListadoCuentas,
    ResultadoAnteriores,
    TotalesCuotas,
    VistaPreviaAnteriores,
)
from app.shared.application.paginacion import Pagina


class CuotaSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cliente_id: int
    nombre: str
    identificacion: str
    tipo_identificacion: str
    telefono: str | None
    correo: str | None
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_recibo: str | None
    total_documento: Decimal | None
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    dias: int | None
    cartera: str
    monto: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal
    pendiente: Decimal
    estado: str
    estado_cuota: str

    @classmethod
    def desde(cls, cuota: CuotaFila) -> CuotaSchema:
        return cls.model_validate(cuota, from_attributes=True)


class TotalesSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cuota: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal
    pendiente: Decimal

    @classmethod
    def desde(cls, totales: TotalesCuotas) -> TotalesSchema:
        return cls.model_validate(totales, from_attributes=True)


class ListadoCuentasSchema(BaseModel):
    data: list[CuotaSchema]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesSchema

    @classmethod
    def desde(cls, listado: ListadoCuentas) -> ListadoCuentasSchema:
        pagina = listado.pagina
        return cls(
            data=[CuotaSchema.desde(f) for f in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
            totales=TotalesSchema.desde(listado.totales),
        )


class ClienteSchema(BaseModel):
    id: int
    nombre: str
    identificacion: str
    tipo_identificacion: str
    telefono: str | None
    correo: str | None


class CabeceraSchema(BaseModel):
    tipo_documento: str
    documento_id: int
    numero_documento: str
    fecha_emision: date
    fecha_vencimiento: date | None
    total: Decimal
    estado: str
    tipo_credito: str | None
    periodicidad: str | None
    cliente: ClienteSchema


class KpisSchema(BaseModel):
    total: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal
    pendiente: Decimal
    cuotas: int
    cuotas_vencidas: int
    cuotas_pagadas: int
    estado_cartera: str


class CobroAplicadoSchema(BaseModel):
    cuota_id: int
    referencia: str
    fecha: date
    monto: Decimal
    estado: str
    cobro_id: int
    numero: int
    numero_cuota: int

    @classmethod
    def desde(cls, cobro: CobroAplicado) -> CobroAplicadoSchema:
        return cls.model_validate(cobro, from_attributes=True)


class CambioSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numero_cuota: int
    campo: str
    valor_anterior: str | None
    valor_nuevo: str | None
    cambiado_por: str | None
    cambiado_en: datetime

    @classmethod
    def desde(cls, cambio: CambioFila) -> CambioSchema:
        return cls.model_validate(cambio, from_attributes=True)


class AuditoriaFilaSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cuota_id: int
    tipo_documento: str
    numero_documento: str | None
    numero_cuota: int
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None

    @classmethod
    def desde(cls, fila: FilaAuditoria) -> AuditoriaFilaSchema:
        return cls.model_validate(fila, from_attributes=True)


class DocumentoSchema(BaseModel):
    cabecera: CabeceraSchema
    kpis: KpisSchema
    editable: bool
    cuotas: list[CuotaSchema]
    cobros_aplicados: list[CobroAplicadoSchema]
    cambios: list[CambioSchema]
    auditoria: list[AuditoriaFilaSchema]

    @classmethod
    def desde(cls, detalle: DocumentoDetalle) -> DocumentoSchema:
        cabecera = detalle.cabecera
        cliente = cabecera.cliente
        totales = detalle.totales
        return cls(
            cabecera=CabeceraSchema(
                tipo_documento=cabecera.tipo_documento,
                documento_id=cabecera.documento_id,
                numero_documento=cabecera.numero_documento,
                fecha_emision=cabecera.fecha_emision,
                fecha_vencimiento=cabecera.fecha_vencimiento,
                total=cabecera.total,
                estado=cabecera.estado,
                tipo_credito=cabecera.tipo_credito,
                periodicidad=cabecera.periodicidad,
                cliente=ClienteSchema(
                    id=cliente.id,
                    nombre=cliente.nombre,
                    identificacion=cliente.identificacion,
                    tipo_identificacion=cliente.tipo_identificacion,
                    telefono=cliente.telefono,
                    correo=cliente.correo,
                ),
            ),
            kpis=KpisSchema(
                total=cabecera.total,
                pagado=totales.pagado,
                retencion=totales.retencion,
                saldo=totales.saldo,
                pendiente=totales.pendiente,
                cuotas=len(detalle.cuotas),
                cuotas_vencidas=detalle.cuotas_vencidas,
                cuotas_pagadas=detalle.cuotas_pagadas,
                estado_cartera=detalle.estado_cartera,
            ),
            editable=detalle.editable,
            cuotas=[CuotaSchema.desde(c) for c in detalle.cuotas],
            cobros_aplicados=[CobroAplicadoSchema.desde(c) for c in detalle.cobros_aplicados],
            cambios=[CambioSchema.desde(c) for c in detalle.cambios],
            auditoria=[AuditoriaFilaSchema.desde(f) for f in detalle.auditoria],
        )


class AuditoriaListadoSchema(BaseModel):
    data: list[AuditoriaFilaSchema]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def desde(cls, pagina: Pagina[FilaAuditoria]) -> AuditoriaListadoSchema:
        return cls(
            data=[AuditoriaFilaSchema.desde(f) for f in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
        )


class CambiosListadoSchema(BaseModel):
    data: list[CambioSchema]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def desde(cls, pagina: Pagina[CambioFila]) -> CambiosListadoSchema:
        return cls(
            data=[CambioSchema.desde(c) for c in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
        )


class CambioCronogramaSchema(BaseModel):
    cuota_id: int = Field(gt=0)
    monto: Decimal | None = Field(default=None, ge=0)
    fecha_vencimiento: date | None = None

    @model_validator(mode="after")
    def _exige_monto_o_fecha(self) -> CambioCronogramaSchema:
        if self.monto is None and self.fecha_vencimiento is None:
            raise ValueError("INDIQUE EL NUEVO MONTO O LA NUEVA FECHA DE LA CUOTA")
        return self

    def a_dominio(self) -> CambioCronograma:
        return CambioCronograma(
            cuota_id=self.cuota_id,
            monto=self.monto,
            fecha_vencimiento=self.fecha_vencimiento,
        )


class VistaPreviaAnterioresSchema(BaseModel):
    cantidad: int
    total: Decimal

    @classmethod
    def desde(cls, vista: VistaPreviaAnteriores) -> VistaPreviaAnterioresSchema:
        return cls(cantidad=vista.cantidad, total=vista.total)


class GenerarAnterioresSchema(BaseModel):
    cliente_id: int | None = Field(default=None, gt=0)


class ResultadoAnterioresSchema(BaseModel):
    creadas: int
    total: Decimal

    @classmethod
    def desde(cls, resultado: ResultadoAnteriores) -> ResultadoAnterioresSchema:
        return cls(creadas=resultado.creadas, total=resultado.total)
