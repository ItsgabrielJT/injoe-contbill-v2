"""Puertos de notas de venta en compras: lo que la aplicación necesita del exterior."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.modules.notas_venta_compra.application.dto import ContextoTenant, NotaRegistro


@dataclass(frozen=True)
class FiltrosNotas:
    pagina: int = 1
    tamanio: int = 25
    busqueda: str | None = None
    estado: str | None = None
    proveedor_id: int | None = None
    emision_desde: date | None = None
    emision_hasta: date | None = None
    condiciones: tuple = ()  # CondicionFiltro validadas (filtro avanzado)
    orden: str = "-fecha_emision"


@dataclass(frozen=True)
class ResumenNota:
    id: int
    registro: NotaRegistro
    proveedor_nombre: str
    proveedor_identificacion: str
    porcentaje: str
    pagado: Decimal
    saldo: Decimal
    stock: str  # INGRESADO | PENDIENTE | "" (no aplica)


@dataclass(frozen=True)
class TotalesNotas:
    subtotal: Decimal
    imponible: Decimal
    imponible_0: Decimal
    iva: Decimal
    total: Decimal
    pagado: Decimal
    saldo: Decimal
    descuento: Decimal = Decimal("0")


@dataclass(frozen=True)
class NombresNota:
    """Nombres legibles de los ids de una nota (para drawer, PDF y auditoría)."""

    proveedor_nombre: str | None
    proveedor_identificacion: str | None
    bodegas: dict[int, str]
    tipo_credito_nombre: str | None
    forma_pago_nombre: str | None
    usuarios: dict[int, str]
    producto_inventario: dict[int, bool]  # producto_id -> aplica_inventario


@dataclass(frozen=True)
class DatosEmpresa:
    nombre: str
    ruc: str
    direccion: str
    logo: bytes | None = None


@dataclass(frozen=True)
class CuotaNota:
    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class MovimientoNota:
    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None
    descripcion: str
    es_reverso: bool
    motivo: str | None
    lineas: tuple[tuple[str | None, Decimal], ...]  # (producto, cantidad)


@dataclass(frozen=True)
class PagoAplicadoNota:
    """Pago que afecta una cuota de la nota (PAGOS APLICADOS)."""

    cuota_id: int
    pago_id: int
    referencia: str
    numero: int
    numero_cuota: int
    fecha: date
    monto: Decimal
    estado: str


class NotaRepository(Protocol):
    async def obtener(self, nota_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaRegistro | None: ...

    async def numero_ocupado(
        self, tenant: ContextoTenant, proveedor_id: int, numero: str, excluir_id: int | None
    ) -> bool: ...

    async def validar_referencias(self, tenant: ContextoTenant, registro: NotaRegistro) -> None: ...

    async def insertar(self, registro: NotaRegistro, tenant: ContextoTenant) -> NotaRegistro: ...

    async def reemplazar(self, registro: NotaRegistro, tenant: ContextoTenant) -> NotaRegistro: ...

    async def marcar_eliminada(self, nota_id: int, tenant: ContextoTenant) -> None: ...

    async def listar(self, filtros: FiltrosNotas, tenant: ContextoTenant) -> tuple[list[ResumenNota], int, TotalesNotas]: ...

    async def auditoria(self, filtros: FiltrosNotas, tenant: ContextoTenant) -> tuple[list[dict], int]: ...

    async def datos_tipo_credito(self, tenant: ContextoTenant, tipo_credito_id: int) -> tuple[int, str] | None: ...

    async def nombres(self, tenant: ContextoTenant, registro: NotaRegistro) -> NombresNota: ...

    async def datos_empresa(self, tenant: ContextoTenant) -> DatosEmpresa: ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def catalogo_items(
        self, tenant: ContextoTenant, busqueda: str | None, proveedor_id: int | None
    ) -> list[dict]: ...

    async def confirmar(self) -> None: ...


class PagosAplicadosPort(Protocol):
    """Pagos que afectan a las cuotas. Lo implementa la infraestructura sobre pagos.public."""

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[PagoAplicadoNota]: ...


class CuentasPorPagarPort(Protocol):
    """Cuotas CxP de la nota. Lo implementa la infraestructura sobre cuentas_por_pagar.public (tipo NVC)."""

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
    ) -> None: ...

    async def listar_cuotas(self, tenant: ContextoTenant, documento_id: int) -> list[CuotaNota]: ...

    async def tiene_abonos(self, tenant: ContextoTenant, documento_id: int) -> bool: ...

    async def anular_cuotas(self, tenant: ContextoTenant, documento_id: int) -> None: ...


class InventarioPort(Protocol):
    """Movimientos de inventario de una nota. Lo implementa la infraestructura sobre inventario.public."""

    async def ingresar_nota(
        self,
        tenant: ContextoTenant,
        *,
        nota_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        bodega_id: int,
        lineas: list[tuple[int, Decimal]],
    ) -> int | None: ...

    async def revertir_nota(
        self,
        tenant: ContextoTenant,
        *,
        nota_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        motivo: str,
    ) -> None: ...

    async def movimientos_nota(self, tenant: ContextoTenant, nota_id: int) -> list[MovimientoNota]: ...


class RelojPort(Protocol):
    """Fecha y hora de Ecuador. La implementación real vive en app/shared/infrastructure/reloj.py."""

    def hoy(self) -> date: ...

    def ahora(self) -> datetime: ...


__all__ = [
    "CuentasPorPagarPort",
    "CuotaNota",
    "DatosEmpresa",
    "FiltrosNotas",
    "InventarioPort",
    "MovimientoNota",
    "NombresNota",
    "NotaRepository",
    "PagoAplicadoNota",
    "PagosAplicadosPort",
    "RelojPort",
    "ResumenNota",
    "TotalesNotas",
]
