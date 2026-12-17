"""Contratos HTTP de pagos a proveedores. Dinero como texto con dos decimales en la salida."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.pagos.application.dto import FormaEntrada, PagoEntrada
from app.modules.pagos.application.views import DetallePago, FilaAuditoriaPago, ListadoPagos, PagoFila, TotalesPagos
from app.shared.application.paginacion import Pagina
from app.shared.domain.dinero import redondear


def _dec(valor: Decimal | None) -> str:
    return str(redondear(valor or Decimal("0")))


class FormaPagoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    forma_pago_id: int = Field(..., gt=0)
    monto: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    cuenta_bancaria_id: int | None = Field(None, gt=0)
    numero_documento: str | None = Field(None, max_length=60)


class PagoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proveedor_id: int = Field(..., gt=0)
    fecha: date
    descripcion: str | None = Field(None, max_length=500)
    cuotas_ids: list[int] = Field(..., min_length=1, max_length=200)
    total: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    formas: list[FormaPagoIn] = Field(..., min_length=1, max_length=20)

    def a_entrada(self) -> PagoEntrada:
        return PagoEntrada(
            proveedor_id=self.proveedor_id,
            fecha=self.fecha,
            descripcion=self.descripcion,
            cuotas_ids=tuple(self.cuotas_ids),
            total=self.total,
            formas=tuple(
                FormaEntrada(
                    forma_pago_id=f.forma_pago_id,
                    monto=f.monto,
                    cuenta_bancaria_id=f.cuenta_bancaria_id,
                    numero_documento=f.numero_documento,
                )
                for f in self.formas
            ),
        )


class AnularIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motivo: str = Field(..., min_length=1, max_length=255)


class TotalesOut(BaseModel):
    total: str
    pagado: str
    retencion: str

    @classmethod
    def desde(cls, t: TotalesPagos) -> "TotalesOut":
        return cls(total=_dec(t.total), pagado=_dec(t.pagado), retencion=_dec(t.retencion))


class PagoFilaOut(BaseModel):
    id: int
    numero: int
    numero_pago: int
    proveedor: dict[str, Any]
    fecha: date
    estado: str
    descripcion: str | None
    documentos: str
    formas: str
    total: str
    pagado: str
    retencion: str
    creado_por: str | None
    procesado_por: str | None
    creado_en: datetime | None
    procesado_en: datetime | None

    @classmethod
    def desde(cls, f: PagoFila) -> "PagoFilaOut":
        return cls(
            id=f.id,
            numero=f.numero,
            numero_pago=f.numero,
            proveedor={"id": f.proveedor_id, "nombre": f.proveedor_nombre, "identificacion": f.identificacion, "correo": f.correo},
            fecha=f.fecha,
            estado=f.estado,
            descripcion=f.descripcion,
            documentos=f.documentos,
            formas=f.formas,
            total=_dec(f.total),
            pagado=_dec(f.total),
            retencion=_dec(Decimal("0")),
            creado_por=f.creado_por,
            procesado_por=f.procesado_por,
            creado_en=f.creado_en,
            procesado_en=f.procesado_en,
        )


class ListadoPagosOut(BaseModel):
    data: list[PagoFilaOut]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesOut

    @classmethod
    def desde(cls, listado: ListadoPagos) -> "ListadoPagosOut":
        pagina: Pagina = listado.pagina
        return cls(
            data=[PagoFilaOut.desde(f) for f in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
            totales=TotalesOut.desde(listado.totales),
        )


class FormaOut(BaseModel):
    id: int
    forma_pago: dict[str, Any]
    cuenta_bancaria: dict[str, Any] | None
    numero_documento: str
    monto: str
    vigente: bool


class CuotaAfectadaOut(BaseModel):
    cuota_id: int
    tipo_documento: str
    documento: dict[str, Any]
    numero_cuota: int
    fecha_vencimiento: date
    monto: str


class AnulacionOut(BaseModel):
    motivo: str
    usuario: str | None
    fecha: datetime | None


class AuditoriaOut(BaseModel):
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


class DetallePagoOut(BaseModel):
    id: int
    numero: int
    numero_pago: int
    proveedor: dict[str, Any]
    fecha: date
    descripcion: str | None
    estado: str
    total: str
    procesado: dict[str, Any]
    formas: list[FormaOut]
    cuotas: list[CuotaAfectadaOut]
    trazabilidad: list[str]
    anulacion: AnulacionOut | None
    auditoria: AuditoriaOut
    banderas: dict[str, bool]

    @classmethod
    def de(cls, d: DetallePago) -> "DetallePagoOut":
        return cls(
            id=d.id,
            numero=d.numero,
            numero_pago=d.numero,
            proveedor={"id": d.proveedor_id, "nombre": d.proveedor_nombre, "identificacion": d.identificacion},
            fecha=d.fecha,
            descripcion=d.descripcion,
            estado=d.estado,
            total=_dec(d.total),
            procesado={"en": d.procesado_en, "por": d.procesado_por},
            formas=[
                FormaOut(
                    id=f.id,
                    forma_pago={"id": f.forma_pago_id, "codigo": f.forma_codigo, "nombre": f.forma_nombre},
                    cuenta_bancaria={"id": f.cuenta_bancaria_id, "banco": f.banco_nombre, "numero": f.numero_cuenta}
                    if f.cuenta_bancaria_id
                    else None,
                    numero_documento=f.numero_documento,
                    monto=_dec(f.monto),
                    vigente=f.vigente,
                )
                for f in d.formas
            ],
            cuotas=[
                CuotaAfectadaOut(
                    cuota_id=c.cuota_id,
                    tipo_documento=c.tipo_documento,
                    documento={"id": c.documento_id, "numero": c.numero_documento},
                    numero_cuota=c.numero_cuota,
                    fecha_vencimiento=c.fecha_vencimiento,
                    monto=_dec(c.monto),
                )
                for c in d.cuotas
            ],
            trazabilidad=d.trazabilidad,
            anulacion=None
            if d.anulacion is None
            else AnulacionOut(motivo=d.anulacion.motivo, usuario=d.anulacion.usuario, fecha=d.anulacion.fecha),
            auditoria=AuditoriaOut(
                creado_por=d.auditoria.creado_por,
                creado_en=d.auditoria.creado_en,
                actualizado_por=d.auditoria.actualizado_por,
                actualizado_en=d.auditoria.actualizado_en,
                eliminado_por=d.auditoria.eliminado_por,
                eliminado_en=d.auditoria.eliminado_en,
            ),
            banderas={"puede_anular": d.puede_anular},
        )


class CreadoOut(BaseModel):
    id: int
    numero: int
    total: str
    estado: str


class FilaAuditoriaOut(BaseModel):
    pago_id: int
    numero: int
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None

    @classmethod
    def desde(cls, f: FilaAuditoriaPago) -> "FilaAuditoriaOut":
        return cls(**{k: getattr(f, k) for k in cls.model_fields})


class AuditoriaListadoOut(BaseModel):
    data: list[FilaAuditoriaOut]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def desde(cls, pagina: Pagina) -> "AuditoriaListadoOut":
        return cls(
            data=[FilaAuditoriaOut.desde(f) for f in pagina.elementos],
            total=pagina.total,
            page=pagina.pagina,
            size=pagina.tamanio,
            pages=pagina.paginas,
        )


class CuotaPendienteOut(BaseModel):
    id: int
    proveedor_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: str
    retencion: str
    pagado: str
    saldo: str
    estado: str

    @classmethod
    def desde(cls, c: Any) -> "CuotaPendienteOut":
        return cls(
            id=c.id,
            proveedor_id=c.proveedor_id,
            tipo_documento=c.tipo_documento,
            documento_id=c.documento_id,
            numero_documento=c.numero_documento,
            numero_cuota=c.numero_cuota,
            fecha_vencimiento=c.fecha_vencimiento,
            monto=_dec(c.monto),
            retencion=_dec(c.retencion),
            pagado=_dec(c.pagado),
            saldo=_dec(c.saldo),
            estado=c.estado,
        )
