"""Consultas de importación de comprobantes y homologación de códigos de proveedor (tablas existentes desde 0012)."""

from __future__ import annotations

from sqlalchemy import String, cast, column, delete, insert, select, table, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.infrastructure.persistence.repositories import SqlAlchemyCompraRepository

_proveedores = table(
    "proveedores",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("identificacion"),
    column("nombres"), column("activo"),
)
_productos = table(
    "productos",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("codigo"), column("nombre"), column("activo"),
)
_servicios = table(
    "servicios",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("codigo"), column("nombre"), column("activo"),
)
_codigos = table(
    "codigos_producto_proveedor",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("proveedor_id"),
    column("codigo_proveedor"), column("producto_id"), column("servicio_id"),
)
_compras = table(
    "compras",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("proveedor_id"),
    column("numero_documento"), column("estado"), column("eliminado_en"), column("xml_content"),
)


def _alcance(tabla, tenant: ContextoTenant):
    return [tabla.c.empresa_id == tenant.empresa_id, tabla.c.punto_emision_id == tenant.punto_emision_id]


class ImportacionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.compras = SqlAlchemyCompraRepository(session)

    async def proveedor_por_identificacion(self, tenant: ContextoTenant, identificacion: str) -> dict | None:
        fila = (
            await self.session.execute(
                select(_proveedores.c.id, _proveedores.c.identificacion, _proveedores.c.nombres, _proveedores.c.activo)
                .where(*_alcance(_proveedores, tenant), _proveedores.c.identificacion == identificacion)
                .order_by(_proveedores.c.id)
                .limit(1)
            )
        ).first()
        if fila is None:
            return None
        return {"id": fila[0], "identificacion": fila[1], "nombres": fila[2], "activo": bool(fila[3])}

    async def producto_por_codigo(self, tenant: ContextoTenant, codigo: str) -> dict | None:
        fila = (
            await self.session.execute(
                select(_productos.c.id, _productos.c.nombre)
                .where(*_alcance(_productos, tenant), _productos.c.codigo == codigo, _productos.c.activo.is_(True))
                .order_by(_productos.c.id)
                .limit(1)
            )
        ).first()
        return {"id": fila[0], "nombre": fila[1]} if fila is not None else None

    async def servicio_por_codigo(self, tenant: ContextoTenant, codigo: str) -> dict | None:
        fila = (
            await self.session.execute(
                select(_servicios.c.id, _servicios.c.nombre)
                .where(*_alcance(_servicios, tenant), _servicios.c.codigo == codigo, _servicios.c.activo.is_(True))
                .order_by(_servicios.c.id)
                .limit(1)
            )
        ).first()
        return {"id": fila[0], "nombre": fila[1]} if fila is not None else None

    async def homologacion(self, tenant: ContextoTenant, proveedor_id: int, codigo: str) -> dict | None:
        fila = (
            await self.session.execute(
                select(_codigos.c.id, _codigos.c.producto_id, _codigos.c.servicio_id, _productos.c.nombre, _servicios.c.nombre)
                .select_from(
                    _codigos.outerjoin(_productos, _productos.c.id == _codigos.c.producto_id)
                    .outerjoin(_servicios, _servicios.c.id == _codigos.c.servicio_id)
                )
                .where(
                    *_alcance(_codigos, tenant),
                    _codigos.c.proveedor_id == proveedor_id,
                    _codigos.c.codigo_proveedor == codigo,
                )
                .limit(1)
            )
        ).first()
        if fila is None:
            return None
        return {
            "id": fila[0],
            "producto_id": fila[1],
            "servicio_id": fila[2],
            "nombre": fila[3] or fila[4],
        }

    async def compra_duplicada(self, tenant: ContextoTenant, proveedor_id: int, numero: str) -> bool:
        fila = (
            await self.session.execute(
                select(_compras.c.id)
                .where(
                    *_alcance(_compras, tenant),
                    _compras.c.proveedor_id == proveedor_id,
                    _compras.c.numero_documento == numero,
                    cast(_compras.c.estado, String) != "ANULADA",
                    _compras.c.eliminado_en.is_(None),
                )
                .limit(1)
            )
        ).first()
        return fila is not None

    async def fijar_xml(self, tenant: ContextoTenant, compra_id: int, xml_content: str) -> None:
        await self.session.execute(
            update(_compras)
            .where(_compras.c.id == compra_id, *_alcance(_compras, tenant))
            .values(xml_content=xml_content)
        )

    async def guardar_homologacion(
        self,
        tenant: ContextoTenant,
        proveedor_id: int,
        codigo: str,
        producto_id: int | None,
        servicio_id: int | None,
    ) -> None:
        """Crea o actualiza la homologación del código del proveedor (clave: empresa, punto, proveedor, código)."""
        existente = (
            await self.session.execute(
                select(_codigos.c.id).where(
                    *_alcance(_codigos, tenant),
                    _codigos.c.proveedor_id == proveedor_id,
                    _codigos.c.codigo_proveedor == codigo,
                )
            )
        ).scalar_one_or_none()
        if existente is None:
            await self.session.execute(
                insert(_codigos).values(
                    empresa_id=tenant.empresa_id,
                    punto_emision_id=tenant.punto_emision_id,
                    proveedor_id=proveedor_id,
                    codigo_proveedor=codigo,
                    producto_id=producto_id,
                    servicio_id=servicio_id,
                )
            )
        else:
            await self.session.execute(
                update(_codigos)
                .where(_codigos.c.id == existente)
                .values(producto_id=producto_id, servicio_id=servicio_id)
            )

    async def listar_homologaciones(self, tenant: ContextoTenant, proveedor_id: int | None) -> list[dict]:
        filtros = _alcance(_codigos, tenant)
        if proveedor_id is not None:
            filtros.append(_codigos.c.proveedor_id == proveedor_id)
        filas = (
            await self.session.execute(
                select(
                    _codigos.c.id,
                    _codigos.c.proveedor_id,
                    _codigos.c.codigo_proveedor,
                    _codigos.c.producto_id,
                    _codigos.c.servicio_id,
                    _productos.c.nombre,
                    _servicios.c.nombre,
                )
                .select_from(
                    _codigos.outerjoin(_productos, _productos.c.id == _codigos.c.producto_id)
                    .outerjoin(_servicios, _servicios.c.id == _codigos.c.servicio_id)
                )
                .where(*filtros)
                .order_by(_codigos.c.proveedor_id, _codigos.c.codigo_proveedor)
                .limit(500)
            )
        ).all()
        return [
            {
                "id": f[0],
                "proveedor_id": f[1],
                "codigo_proveedor": f[2],
                "producto_id": f[3],
                "servicio_id": f[4],
                "nombre": f[5] or f[6],
                "origen": "PRODUCTO" if f[3] is not None else "SERVICIO",
            }
            for f in filas
        ]

    async def eliminar_homologacion(self, tenant: ContextoTenant, homologacion_id: int) -> bool:
        resultado = await self.session.execute(
            delete(_codigos).where(_codigos.c.id == homologacion_id, *_alcance(_codigos, tenant))
        )
        return resultado.rowcount == 1


class RepositorioCompraAtomico(SqlAlchemyCompraRepository):
    """Repositorio de compras para la importación: confirmar() solo hace flush.

    El caso de uso de compras hace commit al final; aquí la transacción la cierra la importación,
    para que el borrador, el XML y las homologaciones se guarden juntos.
    """

    async def confirmar(self) -> None:
        await self.session.flush()
