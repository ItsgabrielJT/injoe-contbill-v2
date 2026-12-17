"""API pública del módulo catálogos para otros módulos.

Todas las funciones reciben una AsyncSession y filtran por empresa_id y punto_emision_id.
Otros módulos no deben importar repositorios ni modelos de este módulo.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalogos.application.dto import ContextoTenant
from app.modules.catalogos.domain.entities import Catalogo
from app.modules.catalogos.infrastructure.persistence.repositories import SqlAlchemyCatalogoRepository

_SEMILLAS_PUNTO = Path(__file__).resolve().parents[3] / "sql" / "catalogos_semillas_punto.sql"

# Usuario 0 solo se usa en lecturas: ContextoTenant lo exige, pero el repositorio no lo registra al leer.
_LECTURA_USUARIO = 0


@dataclass(frozen=True)
class TipoCreditoRef:
    id: int
    nombre: str
    cuotas: int
    periodicidad: str
    activo: bool


@dataclass(frozen=True)
class CuentaBancariaRef:
    id: int
    banco_id: int
    banco_nombre: str | None
    numero_cuenta: str
    tipo: str
    activo: bool


@dataclass(frozen=True)
class TipoRetencionRef:
    id: int
    tipo: str
    codigo_sri: str
    porcentaje: Decimal
    nombre: str
    activo: bool


@dataclass(frozen=True)
class SustentoTributarioRef:
    id: int
    codigo: str
    descripcion: str
    activo: bool


def _tenant(empresa_id: int, punto_emision_id: int) -> ContextoTenant:
    return ContextoTenant(empresa_id=empresa_id, punto_emision_id=punto_emision_id, usuario_id=_LECTURA_USUARIO)


async def obtener_tipo_credito(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, tipo_credito_id: int
) -> TipoCreditoRef | None:
    repo = SqlAlchemyCatalogoRepository(session)
    registro = await repo.obtener(Catalogo.TIPOS_CREDITO, tipo_credito_id, _tenant(empresa_id, punto_emision_id))
    if registro is None:
        return None
    return TipoCreditoRef(
        id=registro.id,
        nombre=registro.valores["nombre"],
        cuotas=registro.valores["cuotas"],
        periodicidad=registro.valores["periodicidad"],
        activo=registro.activo,
    )


async def obtener_cuenta_bancaria(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, cuenta_bancaria_id: int
) -> CuentaBancariaRef | None:
    repo = SqlAlchemyCatalogoRepository(session)
    registro = await repo.obtener(
        Catalogo.CUENTAS_BANCARIAS, cuenta_bancaria_id, _tenant(empresa_id, punto_emision_id)
    )
    if registro is None:
        return None
    return CuentaBancariaRef(
        id=registro.id,
        banco_id=registro.valores["banco_id"],
        banco_nombre=registro.valores.get("banco_nombre"),
        numero_cuenta=registro.valores["numero_cuenta"],
        tipo=registro.valores["tipo"],
        activo=registro.activo,
    )


async def obtener_tipo_retencion(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, tipo_retencion_id: int
) -> TipoRetencionRef | None:
    repo = SqlAlchemyCatalogoRepository(session)
    registro = await repo.obtener(Catalogo.TIPOS_RETENCION, tipo_retencion_id, _tenant(empresa_id, punto_emision_id))
    if registro is None:
        return None
    return TipoRetencionRef(
        id=registro.id,
        tipo=registro.valores["tipo"],
        codigo_sri=registro.valores["codigo_sri"],
        porcentaje=registro.valores["porcentaje"],
        nombre=registro.valores["nombre"],
        activo=registro.activo,
    )


async def obtener_sustento_tributario(session: AsyncSession, sustento_id: int) -> SustentoTributarioRef | None:
    """Sustentos son globales: no dependen de empresa ni de punto."""
    repo = SqlAlchemyCatalogoRepository(session)
    sustento = await repo.obtener_sustento(sustento_id)
    if sustento is None:
        return None
    return SustentoTributarioRef(
        id=sustento.id,
        codigo=sustento.codigo,
        descripcion=sustento.descripcion,
        activo=sustento.activo,
    )


async def obtener_nombres_grupos_proveedor(
    session: AsyncSession, empresa_id: int, punto_emision_id: int, grupo_ids: Iterable[int]
) -> dict[int, str]:
    """Nombre de cada grupo vigente (no eliminado) del tenant. Los ids ajenos o inexistentes no aparecen."""
    repo = SqlAlchemyCatalogoRepository(session)
    return await repo.nombres(
        Catalogo.GRUPOS_PROVEEDOR, list(grupo_ids), _tenant(empresa_id, punto_emision_id)
    )


async def sembrar_catalogos_punto(session: AsyncSession, punto_emision_id: int) -> None:
    """Siembra tipos de crédito, bancos y tipos de retención de un punto nuevo. Idempotente. No hace commit."""
    await session.execute(text(_SEMILLAS_PUNTO.read_text(encoding="utf-8")), {"punto_id": punto_emision_id})
