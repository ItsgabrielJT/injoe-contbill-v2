"""Repositorio SQLAlchemy de comprobantes recibidos: cabeceras, ítems, eventos, proveedores, catálogos y precios.

Toda consulta filtra por empresa_id del tenant. No hace commit: lo confirma el caso de uso.
Las tablas de otros módulos (proveedores, productos, servicios, usuarios, empresas, tipos_credito, códigos y precios)
se leen con table() ligeros, igual que en compras: no se importan modelos ajenos.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import column, delete, func, insert, or_, select, table, update
from sqlalchemy.orm import defer
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ComprobanteRecibidoEventoModel,
    ComprobanteRecibidoItemModel,
    ComprobanteRecibidoModel,
)

UTC = timezone.utc

_empresas = table("empresas", column("id"), column("ruc"))
_usuarios = table("usuarios", column("id"), column("nombre_completo"))
_proveedores = table(
    "proveedores",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("identificacion"),
    column("nombres"), column("razon_social"), column("direccion"), column("activo"),
)
_productos = table(
    "productos",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("codigo"), column("nombre"), column("activo"),
)
_servicios = table(
    "servicios",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("codigo"), column("nombre"), column("activo"),
)
_tipos_credito = table(
    "tipos_credito",
    column("id"), column("empresa_id"), column("punto_emision_id"), column("nombre"), column("cuotas"),
    column("activo"), column("aplica_compra"), column("eliminado_en"),
)
_productos_proveedores = table(
    "productos_proveedores",
    column("id"), column("producto_id"), column("proveedor_id"), column("precio_compra"),
    column("es_principal"), column("creado_en"), column("actualizado_en"),
)


def _escapar_like(texto: str) -> str:
    """Escapa los comodines de LIKE para que el texto libre se busque literal (B3)."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _tiene_xml():
    """Columna booleana: el comprobante tiene XML guardado (sin leer el texto del XML)."""
    return ComprobanteRecibidoModel.xml_contenido.is_not(None)


@dataclass(frozen=True)
class FiltrosListado:
    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    estado: str | None = None
    q: str | None = None
    page: int = 1
    size: int = 50


@dataclass(frozen=True)
class FilaListado:
    comprobante: ComprobanteRecibidoModel
    proveedor_id: int | None
    homologados: int
    total_items: int
    tiene_xml: bool = False


class RepositorioComprobantes:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---------- cabeceras ----------

    async def obtener(
        self, empresa_id: int, punto_emision_id: int, comprobante_id: int, *, bloquear: bool = False
    ) -> ComprobanteRecibidoModel | None:
        """Comprobante de la empresa y del punto del token (otro punto o empresa responde None → 404)."""
        stmt = select(ComprobanteRecibidoModel).where(
            ComprobanteRecibidoModel.id == comprobante_id,
            ComprobanteRecibidoModel.empresa_id == empresa_id,
            ComprobanteRecibidoModel.punto_emision_id == punto_emision_id,
        )
        if bloquear:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def claves_en_empresa(self, empresa_id: int, claves: list[str]) -> set[str]:
        """Claves ya creadas en la empresa, consultadas por lotes (evita una consulta por fila del TXT)."""
        unicas = list(dict.fromkeys(claves))
        encontradas: set[str] = set()
        for inicio in range(0, len(unicas), 500):
            trozo = unicas[inicio:inicio + 500]
            filas = await self.session.scalars(
                select(ComprobanteRecibidoModel.numero_autorizacion).where(
                    ComprobanteRecibidoModel.empresa_id == empresa_id,
                    ComprobanteRecibidoModel.numero_autorizacion.in_(trozo),
                )
            )
            encontradas.update(filas.all())
        return encontradas

    async def clave_existe(self, empresa_id: int, clave: str) -> bool:
        encontrado = await self.session.scalar(
            select(ComprobanteRecibidoModel.id).where(
                ComprobanteRecibidoModel.empresa_id == empresa_id,
                ComprobanteRecibidoModel.numero_autorizacion == clave,
            )
        )
        return encontrado is not None

    def agregar(self, objeto) -> None:
        self.session.add(objeto)

    async def flush(self) -> None:
        await self.session.flush()

    async def eliminar(self, comprobante: ComprobanteRecibidoModel) -> None:
        await self.session.execute(
            delete(ComprobanteRecibidoItemModel).where(ComprobanteRecibidoItemModel.comprobante_id == comprobante.id)
        )
        await self.session.delete(comprobante)

    # ---------- ítems ----------

    async def items(self, comprobante_id: int) -> list[ComprobanteRecibidoItemModel]:
        filas = await self.session.scalars(
            select(ComprobanteRecibidoItemModel)
            .where(ComprobanteRecibidoItemModel.comprobante_id == comprobante_id)
            .order_by(ComprobanteRecibidoItemModel.numero_linea.nulls_last(), ComprobanteRecibidoItemModel.id)
        )
        return list(filas.all())

    async def item(self, comprobante_id: int, item_id: int) -> ComprobanteRecibidoItemModel | None:
        return await self.session.scalar(
            select(ComprobanteRecibidoItemModel).where(
                ComprobanteRecibidoItemModel.id == item_id,
                ComprobanteRecibidoItemModel.comprobante_id == comprobante_id,
            )
        )

    async def conteos_homologacion(self, comprobante_id: int) -> tuple[int, int]:
        """(total de ítems, ítems homologados)."""
        total = await self.session.scalar(
            select(func.count(ComprobanteRecibidoItemModel.id)).where(
                ComprobanteRecibidoItemModel.comprobante_id == comprobante_id
            )
        )
        homologados = await self.session.scalar(
            select(func.count(ComprobanteRecibidoItemModel.id)).where(
                ComprobanteRecibidoItemModel.comprobante_id == comprobante_id,
                or_(
                    ComprobanteRecibidoItemModel.producto_id.is_not(None),
                    ComprobanteRecibidoItemModel.servicio_id.is_not(None),
                ),
            )
        )
        return int(total or 0), int(homologados or 0)

    async def items_con_referencias(self, comprobante_id: int) -> list[tuple]:
        """Ítem + nombre y código del producto o servicio enlazado (None si no hay)."""
        stmt = (
            select(
                ComprobanteRecibidoItemModel,
                _productos.c.nombre,
                _productos.c.codigo,
                _servicios.c.nombre,
                _servicios.c.codigo,
            )
            .outerjoin(_productos, _productos.c.id == ComprobanteRecibidoItemModel.producto_id)
            .outerjoin(_servicios, _servicios.c.id == ComprobanteRecibidoItemModel.servicio_id)
            .where(ComprobanteRecibidoItemModel.comprobante_id == comprobante_id)
            .order_by(ComprobanteRecibidoItemModel.numero_linea.nulls_last(), ComprobanteRecibidoItemModel.id)
        )
        return [tuple(fila) for fila in (await self.session.execute(stmt)).all()]

    # ---------- proveedores del punto ----------

    async def proveedor_id(self, empresa_id: int, punto_emision_id: int, identificacion: str) -> int | None:
        return await self.session.scalar(
            select(_proveedores.c.id).where(
                _proveedores.c.empresa_id == empresa_id,
                _proveedores.c.punto_emision_id == punto_emision_id,
                _proveedores.c.identificacion == identificacion,
            )
        )

    async def empresa_ruc(self, empresa_id: int) -> str:
        ruc = await self.session.scalar(select(_empresas.c.ruc).where(_empresas.c.id == empresa_id))
        return ruc or ""

    async def nombre_usuario(self, usuario_id: int | None) -> str | None:
        if usuario_id is None:
            return None
        return await self.session.scalar(select(_usuarios.c.nombre_completo).where(_usuarios.c.id == usuario_id))

    # ---------- listados ----------

    def _condiciones(self, empresa_id: int, punto_emision_id: int, filtros: FiltrosListado) -> list:
        condiciones = [
            ComprobanteRecibidoModel.empresa_id == empresa_id,
            ComprobanteRecibidoModel.punto_emision_id == punto_emision_id,
        ]
        if filtros.fecha_desde is not None:
            condiciones.append(ComprobanteRecibidoModel.fecha_emision >= filtros.fecha_desde)
        if filtros.fecha_hasta is not None:
            condiciones.append(ComprobanteRecibidoModel.fecha_emision <= filtros.fecha_hasta)
        if filtros.estado:
            condiciones.append(ComprobanteRecibidoModel.estado == filtros.estado)
        if filtros.q and filtros.q.strip():
            patron = "%" + _escapar_like(filtros.q.strip()) + "%"
            condiciones.append(
                or_(
                    ComprobanteRecibidoModel.numero_documento.ilike(patron, escape="\\"),
                    ComprobanteRecibidoModel.ruc_emisor.ilike(patron, escape="\\"),
                    ComprobanteRecibidoModel.razon_social_emisor.ilike(patron, escape="\\"),
                    ComprobanteRecibidoModel.numero_autorizacion.ilike(patron, escape="\\"),
                )
            )
        return condiciones

    def _subconsultas(self):
        item = ComprobanteRecibidoItemModel
        homologados = (
            select(func.count(item.id))
            .where(
                item.comprobante_id == ComprobanteRecibidoModel.id,
                or_(item.producto_id.is_not(None), item.servicio_id.is_not(None)),
            )
            .scalar_subquery()
        )
        total = select(func.count(item.id)).where(item.comprobante_id == ComprobanteRecibidoModel.id).scalar_subquery()
        return homologados, total

    def _join_proveedor(self):
        return (
            (_proveedores.c.empresa_id == ComprobanteRecibidoModel.empresa_id)
            & (_proveedores.c.punto_emision_id == ComprobanteRecibidoModel.punto_emision_id)
            & (_proveedores.c.identificacion == ComprobanteRecibidoModel.ruc_emisor)
        )

    async def listar(self, empresa_id: int, punto_emision_id: int, filtros: FiltrosListado) -> tuple[list[FilaListado], int]:
        condiciones = self._condiciones(empresa_id, punto_emision_id, filtros)
        total = await self.session.scalar(select(func.count(ComprobanteRecibidoModel.id)).where(*condiciones))
        homologados, total_items = self._subconsultas()
        stmt = (
            select(ComprobanteRecibidoModel, _proveedores.c.id, homologados, total_items, _tiene_xml())
            .options(defer(ComprobanteRecibidoModel.xml_contenido))
            .outerjoin(_proveedores, self._join_proveedor())
            .where(*condiciones)
            .order_by(ComprobanteRecibidoModel.fecha_emision.desc(), ComprobanteRecibidoModel.id.desc())
            .offset((filtros.page - 1) * filtros.size)
            .limit(filtros.size)
        )
        filas = (await self.session.execute(stmt)).all()
        return [FilaListado(f[0], f[1], int(f[2] or 0), int(f[3] or 0), bool(f[4])) for f in filas], int(total or 0)

    async def detalle(self, empresa_id: int, punto_emision_id: int, comprobante_id: int) -> FilaListado | None:
        homologados, total_items = self._subconsultas()
        stmt = (
            select(ComprobanteRecibidoModel, _proveedores.c.id, homologados, total_items, _tiene_xml())
            .options(defer(ComprobanteRecibidoModel.xml_contenido))
            .outerjoin(_proveedores, self._join_proveedor())
            .where(
                ComprobanteRecibidoModel.id == comprobante_id,
                ComprobanteRecibidoModel.empresa_id == empresa_id,
                ComprobanteRecibidoModel.punto_emision_id == punto_emision_id,
            )
        )
        fila = (await self.session.execute(stmt)).first()
        if fila is None:
            return None
        return FilaListado(fila[0], fila[1], int(fila[2] or 0), int(fila[3] or 0), bool(fila[4]))

    async def emisores_no_registrados(self, empresa_id: int, punto_emision_id: int) -> list[tuple[str, str, str | None, int]]:
        """RUC emisores de comprobantes del punto que no son proveedor del punto: (ruc, razón social, dirección, cantidad)."""
        stmt = (
            select(
                ComprobanteRecibidoModel.ruc_emisor,
                func.max(ComprobanteRecibidoModel.razon_social_emisor),
                func.max(ComprobanteRecibidoModel.direccion_establecimiento),
                func.count(ComprobanteRecibidoModel.id),
            )
            .where(
                ComprobanteRecibidoModel.empresa_id == empresa_id,
                ComprobanteRecibidoModel.punto_emision_id == punto_emision_id,
                ~select(_proveedores.c.id)
                .where(
                    _proveedores.c.empresa_id == empresa_id,
                    _proveedores.c.punto_emision_id == punto_emision_id,
                    _proveedores.c.identificacion == ComprobanteRecibidoModel.ruc_emisor,
                )
                .exists(),
            )
            .group_by(ComprobanteRecibidoModel.ruc_emisor)
            .order_by(ComprobanteRecibidoModel.ruc_emisor)
        )
        return [(f[0], f[1], f[2], int(f[3])) for f in (await self.session.execute(stmt)).all()]

    # ---------- eventos ----------

    async def eventos(
        self, empresa_id: int, punto_emision_id: int, *, fecha_desde: date | None, fecha_hasta: date | None,
        page: int, size: int,
    ) -> tuple[list[tuple[ComprobanteRecibidoEventoModel, str | None]], int]:
        condiciones = [
            ComprobanteRecibidoEventoModel.empresa_id == empresa_id,
            ComprobanteRecibidoEventoModel.punto_emision_id == punto_emision_id,
        ]
        if fecha_desde is not None:
            condiciones.append(
                ComprobanteRecibidoEventoModel.creado_en >= datetime.combine(fecha_desde, datetime.min.time(), UTC)
            )
        if fecha_hasta is not None:
            fin = datetime.combine(fecha_hasta, datetime.min.time(), UTC) + timedelta(days=1)
            condiciones.append(ComprobanteRecibidoEventoModel.creado_en < fin)
        total = await self.session.scalar(select(func.count(ComprobanteRecibidoEventoModel.id)).where(*condiciones))
        stmt = (
            select(ComprobanteRecibidoEventoModel, _usuarios.c.nombre_completo)
            .outerjoin(_usuarios, _usuarios.c.id == ComprobanteRecibidoEventoModel.usuario_id)
            .where(*condiciones)
            .order_by(ComprobanteRecibidoEventoModel.creado_en.desc(), ComprobanteRecibidoEventoModel.id.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
        filas = (await self.session.execute(stmt)).all()
        return [(f[0], f[1]) for f in filas], int(total or 0)

    # ---------- catálogos y precios ----------

    async def producto_activo(self, empresa_id: int, punto_emision_id: int, producto_id: int) -> int | None:
        return await self.session.scalar(
            select(_productos.c.id).where(
                _productos.c.id == producto_id,
                _productos.c.empresa_id == empresa_id,
                _productos.c.punto_emision_id == punto_emision_id,
                _productos.c.activo.is_(True),
            )
        )

    async def servicio_activo(self, empresa_id: int, punto_emision_id: int, servicio_id: int) -> int | None:
        return await self.session.scalar(
            select(_servicios.c.id).where(
                _servicios.c.id == servicio_id,
                _servicios.c.empresa_id == empresa_id,
                _servicios.c.punto_emision_id == punto_emision_id,
                _servicios.c.activo.is_(True),
            )
        )

    async def credito_contado_id(self, empresa_id: int, punto_emision_id: int) -> int | None:
        """Tipo de crédito CONTADO activo del punto que aplica a compras (decisión 1 de la spec)."""
        return await self.session.scalar(
            select(_tipos_credito.c.id)
            .where(
                _tipos_credito.c.empresa_id == empresa_id,
                _tipos_credito.c.punto_emision_id == punto_emision_id,
                func.upper(_tipos_credito.c.nombre) == "CONTADO",
                _tipos_credito.c.activo.is_(True),
                _tipos_credito.c.aplica_compra.is_(True),
                _tipos_credito.c.eliminado_en.is_(None),
            )
            .order_by(_tipos_credito.c.id)
            .limit(1)
        )

    async def items_homologados_del_ruc(
        self, empresa_id: int, punto_emision_id: int, ruc: str
    ) -> list[ComprobanteRecibidoItemModel]:
        """Ítems ya homologados (producto o servicio) de comprobantes de un RUC emisor en el punto."""
        item = ComprobanteRecibidoItemModel
        filas = await self.session.scalars(
            select(item)
            .join(ComprobanteRecibidoModel, ComprobanteRecibidoModel.id == item.comprobante_id)
            .where(
                ComprobanteRecibidoModel.empresa_id == empresa_id,
                ComprobanteRecibidoModel.punto_emision_id == punto_emision_id,
                ComprobanteRecibidoModel.ruc_emisor == ruc,
                or_(item.producto_id.is_not(None), item.servicio_id.is_not(None)),
            )
            .order_by(item.id)
        )
        return list(filas.all())

    async def upsert_precio_compra(
        self, proveedor_id: int, producto_id: int, precio: Decimal, ahora: datetime
    ) -> None:
        """Mismo patrón que actualizar_precios_compra de compras: update y, si no hay filas, insert sin es_principal."""
        actualizado = await self.session.execute(
            update(_productos_proveedores)
            .where(
                _productos_proveedores.c.producto_id == producto_id,
                _productos_proveedores.c.proveedor_id == proveedor_id,
            )
            .values(precio_compra=precio, actualizado_en=ahora)
        )
        if actualizado.rowcount == 0:
            await self.session.execute(
                insert(_productos_proveedores).values(
                    producto_id=producto_id,
                    proveedor_id=proveedor_id,
                    precio_compra=precio,
                    es_principal=False,
                    creado_en=ahora,
                )
            )
