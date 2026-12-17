from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Catalogo(str, Enum):
    TIPOS_CREDITO = "tipos-credito"
    GRUPOS_PROVEEDOR = "grupos-proveedor"
    BANCOS = "bancos"
    CUENTAS_BANCARIAS = "cuentas-bancarias"
    TIPOS_RETENCION = "tipos-retencion"
    FORMAS_PAGO = "formas-pago"


@dataclass
class Auditoria:
    creado_por: int | None = None
    creado_en: datetime | None = None
    actualizado_por: int | None = None
    actualizado_en: datetime | None = None
    eliminado_por: int | None = None
    eliminado_en: datetime | None = None
    creado_por_nombre: str | None = None
    actualizado_por_nombre: str | None = None
    eliminado_por_nombre: str | None = None


@dataclass
class RegistroCatalogo:
    id: int
    empresa_id: int
    punto_emision_id: int
    activo: bool
    valores: dict[str, Any] = field(default_factory=dict)
    auditoria: Auditoria = field(default_factory=Auditoria)


@dataclass
class SustentoTributario:
    id: int
    codigo: str
    descripcion: str
    activo: bool
    creado_en: datetime | None = None
