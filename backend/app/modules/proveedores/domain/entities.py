from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum


class TipoPersona(str, Enum):
    PERSONA_NATURAL = "PERSONA_NATURAL"
    PERSONA_JURIDICA = "PERSONA_JURIDICA"


def identificacion_valida(valor: str) -> bool:
    limpia = valor.strip()
    return limpia.isdigit() and len(limpia) in (10, 13)


def nombre_valido(valor: str) -> bool:
    return 2 <= len(valor.strip()) <= 255


@dataclass(frozen=True)
class TipoRetencionProveedor:
    id: int
    tipo: str
    codigo_sri: str
    porcentaje: Decimal
    nombre: str


@dataclass
class Proveedor:
    id: int | None
    empresa_id: int
    punto_emision_id: int
    identificacion: str
    nombres: str
    tipo_persona: TipoPersona = TipoPersona.PERSONA_NATURAL
    razon_social: str | None = None
    direccion: str | None = None
    telefono: str | None = None
    correo: str | None = None
    notas: str | None = None
    activo: bool = True
    creado_en: datetime | None = None
    actualizado_en: datetime | None = None
    grupo_proveedor_id: int | None = None
    grupo_proveedor_nombre: str | None = None
    provincia_codigo: str | None = None
    canton_codigo: str | None = None
    parroquia_codigo: str | None = None
    provincia_nombre: str | None = None
    canton_nombre: str | None = None
    parroquia_nombre: str | None = None
    # Solo para escritura: None = no tocar las retenciones; lista = reemplazar (incluye [] para quitar todas).
    tipos_retencion_ids: list[int] | None = None
    tipos_retencion: list[TipoRetencionProveedor] = field(default_factory=list)


@dataclass
class PrecioProveedor:
    id: int | None
    proveedor_id: int
    precio_compra: Decimal
    es_principal: bool = False
    proveedor_nombres: str | None = None
    proveedor_identificacion: str | None = None
    producto_id: int | None = None
    servicio_id: int | None = None
    creado_en: datetime | None = None
    actualizado_en: datetime | None = None
