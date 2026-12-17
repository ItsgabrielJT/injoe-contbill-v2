"""Puertos de notas de crédito de proveedor: lo que la aplicación necesita del exterior."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.modules.notas_credito_proveedor.application.dto import ContextoTenant, NotaCreditoRegistro


@dataclass(frozen=True)
class FiltrosNc:
    pagina: int = 1
    tamanio: int = 25
    busqueda: str | None = None
    estado: str | None = None
    proveedor_id: int | None = None
    tipo: str | None = None
    emision_desde: date | None = None
    emision_hasta: date | None = None
    condiciones: tuple = ()  # CondicionFiltro validadas (filtro avanzado)
    orden: str = "-fecha_emision"


@dataclass(frozen=True)
class ResumenNc:
    id: int
    registro: NotaCreditoRegistro
    proveedor_nombre: str
    proveedor_identificacion: str
    compra_numero: str | None
    aplicado: Decimal
    por_aplicar: Decimal


@dataclass(frozen=True)
class TotalesNc:
    subtotal: Decimal
    imponible: Decimal
    imponible_0: Decimal
    iva: Decimal
    total: Decimal
    aplicado: Decimal
    por_aplicar: Decimal


@dataclass(frozen=True)
class ItemCompraNc:
    id: int
    producto_id: int | None
    servicio_id: int | None
    codigo: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str
    bodega_id: int | None


@dataclass(frozen=True)
class CompraNc:
    id: int
    numero_documento: str
    proveedor_id: int
    estado: str
    fecha_emision: date
    total: Decimal
    items: tuple[ItemCompraNc, ...]


@dataclass(frozen=True)
class NombresNc:
    proveedor_nombre: str | None
    proveedor_identificacion: str | None
    compra_numero: str | None
    compra_fecha: date | None
    bodegas: dict[int, str]
    usuarios: dict[int, str]
    producto_inventario: dict[int, bool]


@dataclass(frozen=True)
class DatosEmpresa:
    nombre: str
    ruc: str
    direccion: str
    logo: bytes | None = None


@dataclass(frozen=True)
class CuotaNc:
    """Cuota CxP de la compra tal como la ve la nota (saldo actual)."""

    id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class CuotaDescontada:
    cuota_id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal


@dataclass(frozen=True)
class MovimientoNc:
    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None
    descripcion: str
    es_reverso: bool
    motivo: str | None
    lineas: tuple[tuple[str | None, Decimal], ...]


@dataclass(frozen=True)
class ReasignacionNc:
    antes: list[dict]
    despues: list[dict]
    total_antes: Decimal
    total_despues: Decimal
    cambiado_por: str | None
    cambiado_en: datetime


class NcRepository(Protocol):
    async def obtener(self, nc_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaCreditoRegistro | None: ...

    async def numero_ocupado(
        self, tenant: ContextoTenant, proveedor_id: int, numero: str, excluir_id: int | None
    ) -> bool: ...

    async def validar_referencias(self, tenant: ContextoTenant, registro: NotaCreditoRegistro) -> None: ...

    async def insertar(self, registro: NotaCreditoRegistro, tenant: ContextoTenant) -> NotaCreditoRegistro: ...

    async def reemplazar(self, registro: NotaCreditoRegistro, tenant: ContextoTenant) -> NotaCreditoRegistro: ...

    async def marcar_eliminada(self, nc_id: int, tenant: ContextoTenant) -> None: ...

    async def listar(self, filtros: FiltrosNc, tenant: ContextoTenant) -> tuple[list[ResumenNc], int, TotalesNc]: ...

    async def auditoria(self, filtros: FiltrosNc, tenant: ContextoTenant) -> tuple[list[dict], int]: ...

    async def nombres(self, tenant: ContextoTenant, registro: NotaCreditoRegistro) -> NombresNc: ...

    async def datos_empresa(self, tenant: ContextoTenant) -> DatosEmpresa: ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def cantidades_devueltas(
        self, tenant: ContextoTenant, compra_item_ids: list[int], excluir_nc_id: int | None
    ) -> dict[int, Decimal]: ...

    async def cuotas_descontadas(self, nc_id: int) -> list[tuple[int, Decimal]]: ...

    async def aplicaciones_activas(self, nc_id: int) -> list[tuple[int, Decimal]]: ...

    async def cancelar_aplicaciones(self, nc_id: int, tenant: ContextoTenant, ahora: datetime) -> None: ...

    async def registrar_aplicaciones(
        self, nc_id: int, tenant: ContextoTenant, reparto: list[tuple[int, Decimal]], ahora: datetime
    ) -> None: ...

    async def reemplazar_cuotas(self, nc_id: int, reparto: list[tuple[int, Decimal]]) -> None: ...

    async def registrar_reasignacion(
        self, nc_id: int, tenant: ContextoTenant, antes: list[dict], despues: list[dict], ahora: datetime
    ) -> None: ...

    async def historial_reasignaciones(self, nc_id: int) -> list[ReasignacionNc]: ...

    async def confirmar(self) -> None: ...


class ComprasPort(Protocol):
    """Compra original de la nota. Lo implementa la infraestructura sobre compras.public (solo lectura)."""

    async def obtener(self, tenant: ContextoTenant, compra_id: int) -> CompraNc | None: ...


class CuentasPorPagarPort(Protocol):
    """Cuotas CxP de la compra. Lo implementa la infraestructura sobre cuentas_por_pagar.public (tipo COM)."""

    async def listar(self, tenant: ContextoTenant, compra_id: int) -> list[CuotaNc]: ...

    async def bloquear(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[CuotaNc]: ...

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...


class InventarioPort(Protocol):
    """Movimientos de inventario de la nota. Lo implementa la infraestructura sobre inventario.public."""

    async def registrar_salida(
        self,
        tenant: ContextoTenant,
        *,
        nc_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        bodega_id: int,
        lineas: list[tuple[int, Decimal]],
    ) -> int | None: ...

    async def revertir(
        self,
        tenant: ContextoTenant,
        *,
        nc_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        motivo: str,
    ) -> None: ...

    async def movimientos(self, tenant: ContextoTenant, nc_id: int) -> list[MovimientoNc]: ...


class RelojPort(Protocol):
    """Fecha y hora de Ecuador. La implementación real vive en app/shared/infrastructure/reloj.py."""

    def hoy(self) -> date: ...

    def ahora(self) -> datetime: ...


__all__ = [
    "CompraNc",
    "ComprasPort",
    "CuentasPorPagarPort",
    "CuotaDescontada",
    "CuotaNc",
    "DatosEmpresa",
    "FiltrosNc",
    "InventarioPort",
    "ItemCompraNc",
    "MovimientoNc",
    "NcRepository",
    "NombresNc",
    "ReasignacionNc",
    "RelojPort",
    "ResumenNc",
    "TotalesNc",
]
