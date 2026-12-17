"""DTO de aplicación de comprobantes recibidos: contexto de carga, resultados por fila y comandos de homologación."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.modules.compras.application.dto import ContextoTenant
from app.modules.inventario.domain.entities import TipoImpuesto

CREADO = "CREADO"
OMITIDO = "OMITIDO"
ERROR = "ERROR"

MODO_PRODUCTO_NUEVO = "producto_nuevo"
MODO_PRODUCTO_EXISTENTE = "producto_existente"
MODO_SERVICIO = "servicio"


@dataclass(frozen=True)
class ContextoCarga:
    """Tenant del usuario más el RUC de la empresa (para validar el receptor)."""

    tenant: ContextoTenant
    ruc_empresa: str


@dataclass(frozen=True)
class Resultado:
    """Resultado por fila de una carga (XML, clave de acceso o línea de job)."""

    estado: str
    motivo: str | None = None
    id: int | None = None


@dataclass(frozen=True)
class ProductoNuevo:
    codigo: str
    nombre: str
    categoria_id: int | None
    descripcion: str | None = None
    codigo_barras: str | None = None
    unidad_medida: str = "UN"
    precio_venta: Decimal = Decimal("0")
    tipo_impuesto: TipoImpuesto | None = None
    aplica_iva: bool | None = None
    activo: bool = True


@dataclass(frozen=True)
class HomologacionCmd:
    modo: str
    producto: ProductoNuevo | None = None
    producto_id: int | None = None
    servicio_id: int | None = None


@dataclass(frozen=True)
class FilaHomologacion:
    comprobante_id: int
    item_id: int
    cmd: HomologacionCmd


@dataclass(frozen=True)
class FilaRegistroProveedor:
    identificacion: str
    tipo_persona: str
    nombres: str
    razon_social: str | None = None
    direccion: str | None = None
    telefono: str | None = None
    correo: str | None = None
    grupo_proveedor_id: int | None = None
    activo: bool = True

