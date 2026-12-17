"""API pública del módulo proveedores para otros módulos (importación de comprobantes de compra).

Reglas:
- Usa las mismas validaciones de dominio que el alta normal (identificación, nombre, duplicado).
- Nunca hace commit: solo flush. La transacción la cierra quien llama, así el alta se revierte si la operación falla.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.proveedores.application.dto import ContextoTenant, CrearProveedorCommand
from app.modules.proveedores.domain.entities import Proveedor, identificacion_valida, nombre_valido
from app.modules.proveedores.domain.exceptions import (
    IdentificacionDuplicada,
    IdentificacionInvalida,
    IdentificacionRequerida,
    NombreRequerido,
)
from app.modules.proveedores.infrastructure.persistence.repositories import SqlAlchemyProveedorRepository


async def crear_proveedor(session: AsyncSession, tenant: ContextoTenant, datos: CrearProveedorCommand) -> Proveedor:
    """Crea el proveedor dentro de la transacción de la sesión recibida (solo flush)."""
    identificacion = datos.identificacion.strip()
    nombres = datos.nombres.strip()
    if not identificacion:
        raise IdentificacionRequerida()
    if not identificacion_valida(identificacion):
        raise IdentificacionInvalida()
    if not nombre_valido(nombres):
        raise NombreRequerido()
    repo = SqlAlchemyProveedorRepository(session)
    if await repo.obtener_por_identificacion(identificacion, tenant.empresa_id, tenant.punto_emision_id):
        raise IdentificacionDuplicada()
    return await repo.guardar(
        Proveedor(
            id=None,
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            identificacion=identificacion,
            nombres=nombres,
            tipo_persona=datos.tipo_persona,
            razon_social=datos.razon_social.strip() if datos.razon_social else None,
            direccion=datos.direccion.strip() if datos.direccion else None,
            telefono=datos.telefono.strip() if datos.telefono else None,
            correo=datos.correo.strip() if datos.correo else None,
            direccion_fiscal=datos.direccion_fiscal.strip() if datos.direccion_fiscal else None,
            telefono_fiscal=datos.telefono_fiscal.strip() if datos.telefono_fiscal else None,
            correo_fiscal=datos.correo_fiscal.strip() if datos.correo_fiscal else None,
            notas=datos.notas.strip() if datos.notas else None,
            activo=datos.activo,
            grupo_proveedor_id=None,
        ),
        confirmar=False,
    )
