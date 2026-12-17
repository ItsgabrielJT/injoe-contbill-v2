from dataclasses import dataclass
from decimal import Decimal

from app.modules.proveedores.domain.entities import TipoPersona
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro


@dataclass(frozen=True)
class ContextoTenant:
    empresa_id: int
    punto_emision_id: int


@dataclass(frozen=True)
class CrearProveedorCommand:
    identificacion: str
    nombres: str
    tipo_persona: TipoPersona = TipoPersona.PERSONA_NATURAL
    razon_social: str | None = None
    direccion: str | None = None
    telefono: str | None = None
    correo: str | None = None
    notas: str | None = None
    activo: bool = True
    grupo_proveedor_id: int | None = None
    provincia_codigo: str | None = None
    canton_codigo: str | None = None
    parroquia_codigo: str | None = None
    tipos_retencion_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class ActualizarProveedorCommand:
    proveedor_id: int
    identificacion: str | None = None
    nombres: str | None = None
    tipo_persona: TipoPersona | None = None
    razon_social: str | None = None
    direccion: str | None = None
    telefono: str | None = None
    correo: str | None = None
    notas: str | None = None
    activo: bool | None = None
    grupo_proveedor_id: int | None = None
    cambiar_grupo: bool = False
    provincia_codigo: str | None = None
    canton_codigo: str | None = None
    parroquia_codigo: str | None = None
    # Nombres de los campos de ubicación que llegaron en la petición: solo esos se modifican (null limpia).
    ubicacion_enviada: frozenset[str] = frozenset()
    # None = no tocar retenciones; tupla = reemplazar (incluye () para quitar todas).
    tipos_retencion_ids: tuple[int, ...] | None = None


@dataclass(frozen=True)
class ListarProveedoresQuery:
    page: int = 1
    size: int = 10
    search: str | None = None
    activo: bool | None = None
    condiciones: tuple[CondicionFiltro, ...] = ()
    orden: str | None = None


@dataclass(frozen=True)
class UpsertPrecioCommand:
    proveedor_id: int
    precio_compra: Decimal
    es_principal: bool = False
    producto_id: int | None = None
    servicio_id: int | None = None
    relacion_id: int | None = None
