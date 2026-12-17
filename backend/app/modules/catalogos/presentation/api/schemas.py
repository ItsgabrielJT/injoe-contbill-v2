from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.modules.catalogos.domain.entities import RegistroCatalogo, SustentoTributario


class TipoCreditoCrear(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=100)
    cuotas: int = Field(..., ge=1, le=360)
    periodicidad: str = Field(..., min_length=1, max_length=10)
    orden: int = Field(0, ge=0, le=9999)
    aplica_venta: bool = True
    aplica_compra: bool = True
    activo: bool = True


class TipoCreditoActualizar(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    cuotas: int | None = Field(None, ge=1, le=360)
    periodicidad: str | None = Field(None, min_length=1, max_length=10)
    orden: int | None = Field(None, ge=0, le=9999)
    aplica_venta: bool | None = None
    aplica_compra: bool | None = None


class GrupoProveedorCrear(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)
    activo: bool = True


class GrupoProveedorActualizar(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)


class BancoCrear(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=150)
    activo: bool = True


class BancoActualizar(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=150)


class CuentaBancariaCrear(BaseModel):
    banco_id: int = Field(..., ge=1)
    numero_cuenta: str = Field(..., min_length=1, max_length=50)
    tipo: str = Field(..., min_length=1, max_length=10)
    saldo: Decimal = Field(Decimal("0"))
    activo: bool = True


class CuentaBancariaActualizar(BaseModel):
    banco_id: int | None = Field(None, ge=1)
    numero_cuenta: str | None = Field(None, min_length=1, max_length=50)
    tipo: str | None = Field(None, min_length=1, max_length=10)
    saldo: Decimal | None = None


class TipoRetencionCrear(BaseModel):
    tipo: str = Field(..., min_length=1, max_length=10)
    codigo_sri: str = Field(..., min_length=1, max_length=10)
    porcentaje: Decimal = Field(..., ge=0, le=100)
    nombre: str = Field(..., min_length=1, max_length=255)
    activo: bool = True


class TipoRetencionActualizar(BaseModel):
    tipo: str | None = Field(None, min_length=1, max_length=10)
    codigo_sri: str | None = Field(None, min_length=1, max_length=10)
    porcentaje: Decimal | None = Field(None, ge=0, le=100)
    nombre: str | None = Field(None, min_length=1, max_length=255)


class FormaPagoCrear(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=30)
    nombre: str = Field(..., min_length=1, max_length=100)
    descripcion: str | None = Field(None, max_length=250)
    forma_pago_sri_id: int = Field(..., ge=1)
    aplica_venta: bool = True
    aplica_compra: bool = True
    activo: bool = True


class FormaPagoActualizar(BaseModel):
    codigo: str | None = Field(None, min_length=1, max_length=30)
    nombre: str | None = Field(None, min_length=1, max_length=100)
    descripcion: str | None = Field(None, max_length=250)
    forma_pago_sri_id: int | None = Field(None, ge=1)
    aplica_venta: bool | None = None
    aplica_compra: bool | None = None


def registro_a_dict(registro: RegistroCatalogo) -> dict[str, Any]:
    auditoria = registro.auditoria
    return {
        "id": registro.id,
        "empresa_id": registro.empresa_id,
        "punto_emision_id": registro.punto_emision_id,
        "activo": registro.activo,
        **registro.valores,
        "creado_por": auditoria.creado_por,
        "creado_en": auditoria.creado_en,
        "creado_por_nombre": auditoria.creado_por_nombre,
        "actualizado_por": auditoria.actualizado_por,
        "actualizado_en": auditoria.actualizado_en,
        "actualizado_por_nombre": auditoria.actualizado_por_nombre,
        "eliminado_por": auditoria.eliminado_por,
        "eliminado_en": auditoria.eliminado_en,
        "eliminado_por_nombre": auditoria.eliminado_por_nombre,
    }


def sustento_a_dict(sustento: SustentoTributario) -> dict[str, Any]:
    return {
        "id": sustento.id,
        "codigo": sustento.codigo,
        "descripcion": sustento.descripcion,
        "activo": sustento.activo,
        "creado_en": sustento.creado_en,
    }
