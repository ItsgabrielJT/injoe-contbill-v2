"""Puertos de compras: lo que la aplicación necesita del exterior (persistencia, cuentas por pagar, inventario, reloj)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.modules.compras.application.dto import CompraRegistro, ContextoTenant


@dataclass(frozen=True)
class FiltrosCompras:
    pagina: int = 1
    tamanio: int = 25
    busqueda: str | None = None
    estado: str | None = None
    proveedor_id: int | None = None
    tipo_credito_id: int | None = None
    emision_desde: date | None = None
    emision_hasta: date | None = None
    condiciones: tuple = ()  # CondicionFiltro validadas (filtro avanzado)
    orden: str = "-fecha_emision"


@dataclass(frozen=True)
class ResumenCompra:
    id: int
    registro: CompraRegistro
    proveedor_nombre: str
    proveedor_identificacion: str
    tipo_credito_nombre: str | None
    sustento_codigo: str | None
    sustento_descripcion: str | None
    porcentaje: str
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal


@dataclass(frozen=True)
class TotalesCompras:
    subtotal: Decimal
    imponible: Decimal
    imponible_0: Decimal
    iva: Decimal
    total: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal


@dataclass(frozen=True)
class NombresCompra:
    """Nombres legibles de los ids de una compra (para drawer, PDF y auditoría)."""

    proveedor_nombre: str | None
    proveedor_identificacion: str | None
    bodegas: dict[int, str]
    tipo_credito_nombre: str | None
    sustento_codigo: str | None
    sustento_descripcion: str | None
    forma_pago_nombre: str | None
    tipos_retencion: dict[int, tuple[str, str, str]]  # id -> (tipo, codigo_sri, nombre)
    usuarios: dict[int, str]
    producto_inventario: dict[int, bool]  # producto_id -> aplica_inventario


@dataclass(frozen=True)
class DatosEmpresa:
    nombre: str
    ruc: str
    direccion: str
    logo: bytes | None = None


@dataclass(frozen=True)
class TipoRetencionProveedor:
    """Retención asignada al proveedor (precarga de compras)."""

    id: int
    tipo: str
    codigo_sri: str
    porcentaje: Decimal
    nombre: str


@dataclass(frozen=True)
class DatosProveedorCompra:
    direccion: str | None


@dataclass(frozen=True)
class CuotaCompra:
    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class MovimientoCompra:
    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None
    descripcion: str
    es_reverso: bool
    motivo: str | None
    lineas: tuple[tuple[str | None, Decimal], ...]  # (producto, cantidad)


class CompraRepository(Protocol):
    async def obtener(self, compra_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> CompraRegistro | None: ...

    async def numero_ocupado(
        self, tenant: ContextoTenant, proveedor_id: int, numero: str, excluir_id: int | None
    ) -> bool: ...

    async def validar_referencias(self, tenant: ContextoTenant, registro: CompraRegistro) -> None: ...

    async def insertar(self, registro: CompraRegistro, tenant: ContextoTenant) -> CompraRegistro: ...

    async def reemplazar(self, registro: CompraRegistro, tenant: ContextoTenant) -> CompraRegistro: ...

    async def marcar_eliminada(self, compra_id: int, tenant: ContextoTenant) -> None: ...

    async def listar(self, filtros: FiltrosCompras, tenant: ContextoTenant) -> tuple[list[ResumenCompra], int, TotalesCompras]: ...

    async def auditoria(self, filtros: FiltrosCompras, tenant: ContextoTenant) -> tuple[list[dict], int]: ...

    async def empresa_es_agente(self, tenant: ContextoTenant) -> bool: ...

    async def tipos_retencion(self, tenant: ContextoTenant, ids: list[int]) -> dict[int, tuple[str, Decimal]]: ...

    async def datos_proveedor(self, tenant: ContextoTenant, proveedor_id: int) -> DatosProveedorCompra | None: ...

    async def tipos_retencion_proveedor(
        self, tenant: ContextoTenant, proveedor_id: int
    ) -> list[TipoRetencionProveedor]: ...

    async def actualizar_precios_compra(self, tenant: ContextoTenant, registro: CompraRegistro) -> None: ...

    async def datos_tipo_credito(self, tenant: ContextoTenant, tipo_credito_id: int) -> tuple[int, str] | None: ...

    async def nombres(self, tenant: ContextoTenant, registro: CompraRegistro) -> NombresCompra: ...

    async def datos_empresa(self, tenant: ContextoTenant) -> DatosEmpresa: ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def catalogo_items(
        self, tenant: ContextoTenant, busqueda: str | None, proveedor_id: int | None
    ) -> list[dict]: ...

    async def confirmar(self) -> None: ...


@dataclass(frozen=True)
class PagoAplicadoCompra:
    """Pago que afecta una cuota de la compra (PAGOS APLICADOS). Misma forma que PagoAplicado de CxP."""

    cuota_id: int
    pago_id: int
    referencia: str
    numero: int
    numero_cuota: int
    fecha: date
    monto: Decimal
    estado: str


class PagosAplicadosPort(Protocol):
    """Pagos que afectan a las cuotas. Lo implementa la infraestructura sobre pagos.public."""

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[PagoAplicadoCompra]: ...


class CuentasPorPagarPort(Protocol):
    """Cuotas CxP del documento compra. Lo implementa la infraestructura sobre cuentas_por_pagar.public."""

    async def crear_cuotas(
        self,
        tenant: ContextoTenant,
        *,
        proveedor_id: int,
        documento_id: int,
        total: Decimal,
        fecha_emision: date,
        fecha_base: date,
        cuotas: int,
        periodicidad: str,
        retencion: Decimal,
    ) -> None: ...

    async def listar_cuotas(self, tenant: ContextoTenant, documento_id: int) -> list[CuotaCompra]: ...

    async def tiene_abonos(self, tenant: ContextoTenant, documento_id: int) -> bool: ...

    async def anular_cuotas(self, tenant: ContextoTenant, documento_id: int) -> None: ...

    async def recalcular_retencion(self, tenant: ContextoTenant, documento_id: int, retencion: Decimal) -> None: ...


class InventarioPort(Protocol):
    """Movimientos de inventario de una compra. Lo implementa la infraestructura sobre inventario.public."""

    async def ingresar_compra(
        self,
        tenant: ContextoTenant,
        *,
        compra_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        bodega_id: int,
        lineas: list[tuple[int, Decimal]],
    ) -> int | None: ...

    async def revertir_compra(
        self,
        tenant: ContextoTenant,
        *,
        compra_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        motivo: str,
    ) -> None: ...

    async def movimientos_compra(self, tenant: ContextoTenant, compra_id: int) -> list[MovimientoCompra]: ...


class NotasCreditoPort(Protocol):
    """Notas de crédito de proveedor vigentes de la compra. Lo implementa la infraestructura sobre notas_credito_proveedor.public."""

    async def vigentes(self, tenant: ContextoTenant, compra_id: int) -> list[str]: ...

    async def cantidades_devueltas(self, tenant: ContextoTenant, compra_item_ids: list[int]) -> dict[int, Decimal]: ...


class RelojPort(Protocol):
    """Fecha y hora de Ecuador. La implementación real vive en app/shared/infrastructure/reloj.py."""

    def hoy(self) -> date: ...

    def ahora(self) -> datetime: ...


__all__ = [
    "CompraRepository",
    "PagoAplicadoCompra",
    "PagosAplicadosPort",
    "CuentasPorPagarPort",
    "CuotaCompra",
    "DatosEmpresa",
    "DatosProveedorCompra",
    "FiltrosCompras",
    "TipoRetencionProveedor",
    "InventarioPort",
    "MovimientoCompra",
    "NotasCreditoPort",
    "NombresCompra",
    "RelojPort",
    "ResumenCompra",
    "TotalesCompras",
]
