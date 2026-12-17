from decimal import Decimal

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.proveedores.application.dto import ListarProveedoresQuery
from app.modules.catalogos.infrastructure.persistence.models import TipoRetencionModel
from app.modules.proveedores.domain.entities import PrecioProveedor, Proveedor, TipoRetencionProveedor
from app.modules.proveedores.infrastructure.persistence.filtros import condiciones_sql, orden_sql
from app.modules.identidad.infrastructure.persistence.models import EmpresaModel, UsuarioModel
from app.modules.proveedores.infrastructure.persistence.models import (
    ProductoProveedorModel,
    ProveedorModel,
    ProveedorTipoRetencionModel,
    ServicioProveedorModel,
)


def _proveedor(model: ProveedorModel) -> Proveedor:
    return Proveedor(
        id=model.id,
        empresa_id=model.empresa_id,
        punto_emision_id=model.punto_emision_id,
        identificacion=model.identificacion,
        nombres=model.nombres,
        tipo_persona=model.tipo_persona,
        razon_social=model.razon_social,
        direccion=model.direccion,
        telefono=model.telefono,
        correo=model.correo,
        notas=model.notas,
        activo=model.activo,
        creado_en=model.creado_en,
        actualizado_en=model.actualizado_en,
        grupo_proveedor_id=model.grupo_proveedor_id,
        provincia_codigo=model.provincia_codigo,
        canton_codigo=model.canton_codigo,
        parroquia_codigo=model.parroquia_codigo,
    )


def _precio_producto(model: ProductoProveedorModel) -> PrecioProveedor:
    return PrecioProveedor(
        id=model.id,
        proveedor_id=model.proveedor_id,
        precio_compra=Decimal(model.precio_compra),
        es_principal=model.es_principal,
        proveedor_nombres=model.proveedor.nombres if model.proveedor else None,
        proveedor_identificacion=model.proveedor.identificacion if model.proveedor else None,
        producto_id=model.producto_id,
        creado_en=model.creado_en,
        actualizado_en=model.actualizado_en,
    )


def _precio_servicio(model: ServicioProveedorModel) -> PrecioProveedor:
    return PrecioProveedor(
        id=model.id,
        proveedor_id=model.proveedor_id,
        precio_compra=Decimal(model.precio_compra),
        es_principal=model.es_principal,
        proveedor_nombres=model.proveedor.nombres if model.proveedor else None,
        proveedor_identificacion=model.proveedor.identificacion if model.proveedor else None,
        servicio_id=model.servicio_id,
        creado_en=model.creado_en,
        actualizado_en=model.actualizado_en,
    )


class SqlAlchemyProveedorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _alcance(self, empresa_id: int, punto_emision_id: int):
        return (
            ProveedorModel.empresa_id == empresa_id,
            ProveedorModel.punto_emision_id == punto_emision_id,
        )

    async def obtener_por_id(self, proveedor_id: int, empresa_id: int, punto_emision_id: int) -> Proveedor | None:
        result = await self.session.execute(
            select(ProveedorModel).where(ProveedorModel.id == proveedor_id, *self._alcance(empresa_id, punto_emision_id))
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        proveedor = _proveedor(model)
        await self._completar_tipos([proveedor])
        return proveedor

    async def _completar_tipos(self, proveedores: list[Proveedor]) -> None:
        ids = [item.id for item in proveedores if item.id is not None]
        if not ids:
            return
        stmt = (
            select(ProveedorTipoRetencionModel.proveedor_id, TipoRetencionModel)
            .join(TipoRetencionModel, TipoRetencionModel.id == ProveedorTipoRetencionModel.tipo_retencion_id)
            .where(ProveedorTipoRetencionModel.proveedor_id.in_(ids))
            .order_by(ProveedorTipoRetencionModel.proveedor_id, TipoRetencionModel.id)
        )
        mapa: dict[int, list[TipoRetencionProveedor]] = {}
        for proveedor_id, tipo in (await self.session.execute(stmt)).all():
            mapa.setdefault(proveedor_id, []).append(
                TipoRetencionProveedor(
                    id=tipo.id,
                    tipo=tipo.tipo,
                    codigo_sri=tipo.codigo_sri,
                    porcentaje=Decimal(tipo.porcentaje),
                    nombre=tipo.nombre,
                )
            )
        for item in proveedores:
            item.tipos_retencion = mapa.get(item.id, []) if item.id is not None else []

    async def obtener_por_identificacion(
        self, identificacion: str, empresa_id: int, punto_emision_id: int
    ) -> Proveedor | None:
        result = await self.session.execute(
            select(ProveedorModel).where(
                ProveedorModel.identificacion == identificacion,
                *self._alcance(empresa_id, punto_emision_id),
            )
        )
        model = result.scalar_one_or_none()
        return _proveedor(model) if model else None

    async def listar(
        self, empresa_id: int, punto_emision_id: int, query: ListarProveedoresQuery
    ) -> tuple[list[Proveedor], int]:
        stmt = select(ProveedorModel).where(*self._alcance(empresa_id, punto_emision_id))
        if query.search:
            termino = f"%{query.search.strip()}%"
            stmt = stmt.where(
                or_(
                    ProveedorModel.nombres.ilike(termino),
                    ProveedorModel.identificacion.ilike(termino),
                    ProveedorModel.razon_social.ilike(termino),
                    ProveedorModel.correo.ilike(termino),
                )
            )
        if query.activo is not None:
            stmt = stmt.where(ProveedorModel.activo == query.activo)
        if query.condiciones:
            stmt = stmt.where(*condiciones_sql(query.condiciones))
        total = (await self.session.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
        stmt = stmt.order_by(*orden_sql(query.orden))
        stmt = stmt.offset((query.page - 1) * query.size).limit(query.size)
        models = list((await self.session.execute(stmt)).scalars().all())
        proveedores = [_proveedor(model) for model in models]
        await self._completar_tipos(proveedores)
        return proveedores, total

    async def datos_encabezado(self, empresa_id: int, usuario_id: int | None) -> tuple[str, str | None, str | None]:
        empresa = (
            await self.session.execute(select(EmpresaModel.nombre, EmpresaModel.ruc).where(EmpresaModel.id == empresa_id))
        ).first()
        usuario = None
        if usuario_id is not None:
            usuario = (
                await self.session.execute(select(UsuarioModel.nombre_completo).where(UsuarioModel.id == usuario_id))
            ).scalar_one_or_none()
        return (empresa[0] if empresa else "", empresa[1] if empresa else None, usuario)

    async def guardar(self, proveedor: Proveedor, *, confirmar: bool = True) -> Proveedor:
        if proveedor.id is None:
            model = ProveedorModel(empresa_id=proveedor.empresa_id, punto_emision_id=proveedor.punto_emision_id)
            self.session.add(model)
        else:
            result = await self.session.execute(select(ProveedorModel).where(ProveedorModel.id == proveedor.id))
            model = result.scalar_one()
        model.identificacion = proveedor.identificacion
        model.nombres = proveedor.nombres
        model.tipo_persona = proveedor.tipo_persona
        model.razon_social = proveedor.razon_social
        model.direccion = proveedor.direccion
        model.telefono = proveedor.telefono
        model.correo = proveedor.correo
        model.notas = proveedor.notas
        model.activo = proveedor.activo
        model.grupo_proveedor_id = proveedor.grupo_proveedor_id
        model.provincia_codigo = proveedor.provincia_codigo
        model.canton_codigo = proveedor.canton_codigo
        model.parroquia_codigo = proveedor.parroquia_codigo
        await self.session.flush()
        if proveedor.tipos_retencion_ids is not None:
            await self.session.execute(
                delete(ProveedorTipoRetencionModel).where(ProveedorTipoRetencionModel.proveedor_id == model.id)
            )
            if proveedor.tipos_retencion_ids:
                self.session.add_all(
                    [
                        ProveedorTipoRetencionModel(proveedor_id=model.id, tipo_retencion_id=tipo_id)
                        for tipo_id in dict.fromkeys(proveedor.tipos_retencion_ids)
                    ]
                )
            await self.session.flush()
        if confirmar:
            await self.session.commit()
        await self.session.refresh(model)
        guardado = _proveedor(model)
        await self._completar_tipos([guardado])
        return guardado

    async def eliminar(self, proveedor_id: int, empresa_id: int, punto_emision_id: int) -> bool:
        result = await self.session.execute(
            delete(ProveedorModel).where(ProveedorModel.id == proveedor_id, *self._alcance(empresa_id, punto_emision_id))
        )
        await self.session.commit()
        return result.rowcount > 0

    async def esta_en_uso(self, proveedor_id: int) -> bool:
        productos = (
            await self.session.execute(
                select(func.count()).select_from(ProductoProveedorModel).where(ProductoProveedorModel.proveedor_id == proveedor_id)
            )
        ).scalar_one()
        servicios = (
            await self.session.execute(
                select(func.count()).select_from(ServicioProveedorModel).where(ServicioProveedorModel.proveedor_id == proveedor_id)
            )
        ).scalar_one()
        return productos > 0 or servicios > 0


class SqlAlchemyPrecioProveedorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def listar_producto(self, producto_id: int, empresa_id: int, punto_emision_id: int) -> list[PrecioProveedor]:
        result = await self.session.execute(
            select(ProductoProveedorModel)
            .options(selectinload(ProductoProveedorModel.proveedor))
            .join(ProveedorModel)
            .where(
                ProductoProveedorModel.producto_id == producto_id,
                ProveedorModel.empresa_id == empresa_id,
                ProveedorModel.punto_emision_id == punto_emision_id,
            )
            .order_by(ProductoProveedorModel.es_principal.desc(), ProductoProveedorModel.id)
        )
        return [_precio_producto(model) for model in result.scalars().all()]

    async def listar_servicio(self, servicio_id: int, empresa_id: int, punto_emision_id: int) -> list[PrecioProveedor]:
        result = await self.session.execute(
            select(ServicioProveedorModel)
            .options(selectinload(ServicioProveedorModel.proveedor))
            .join(ProveedorModel)
            .where(
                ServicioProveedorModel.servicio_id == servicio_id,
                ProveedorModel.empresa_id == empresa_id,
                ProveedorModel.punto_emision_id == punto_emision_id,
            )
            .order_by(ServicioProveedorModel.es_principal.desc(), ServicioProveedorModel.id)
        )
        return [_precio_servicio(model) for model in result.scalars().all()]

    async def obtener(self, relacion_id: int) -> PrecioProveedor | None:
        result = await self.session.execute(
            select(ProductoProveedorModel)
            .options(selectinload(ProductoProveedorModel.proveedor))
            .where(ProductoProveedorModel.id == relacion_id)
        )
        model = result.scalar_one_or_none()
        if model:
            return _precio_producto(model)
        result = await self.session.execute(
            select(ServicioProveedorModel)
            .options(selectinload(ServicioProveedorModel.proveedor))
            .where(ServicioProveedorModel.id == relacion_id)
        )
        model_s = result.scalar_one_or_none()
        return _precio_servicio(model_s) if model_s else None

    async def obtener_par_producto(self, producto_id: int, proveedor_id: int) -> PrecioProveedor | None:
        result = await self.session.execute(
            select(ProductoProveedorModel)
            .options(selectinload(ProductoProveedorModel.proveedor))
            .where(
                ProductoProveedorModel.producto_id == producto_id,
                ProductoProveedorModel.proveedor_id == proveedor_id,
            )
        )
        model = result.scalar_one_or_none()
        return _precio_producto(model) if model else None

    async def obtener_par_servicio(self, servicio_id: int, proveedor_id: int) -> PrecioProveedor | None:
        result = await self.session.execute(
            select(ServicioProveedorModel)
            .options(selectinload(ServicioProveedorModel.proveedor))
            .where(
                ServicioProveedorModel.servicio_id == servicio_id,
                ServicioProveedorModel.proveedor_id == proveedor_id,
            )
        )
        model = result.scalar_one_or_none()
        return _precio_servicio(model) if model else None

    async def guardar(self, precio: PrecioProveedor) -> PrecioProveedor:
        if precio.producto_id:
            if precio.id is None:
                model: ProductoProveedorModel | ServicioProveedorModel = ProductoProveedorModel(producto_id=precio.producto_id)
                self.session.add(model)
            else:
                result = await self.session.execute(select(ProductoProveedorModel).where(ProductoProveedorModel.id == precio.id))
                model = result.scalar_one()
            if precio.es_principal:
                await self.session.execute(
                    ProductoProveedorModel.__table__.update()
                    .where(ProductoProveedorModel.producto_id == precio.producto_id)
                    .values(es_principal=False)
                )
            model.proveedor_id = precio.proveedor_id
            model.precio_compra = precio.precio_compra
            model.es_principal = precio.es_principal
            await self.session.commit()
            await self.session.refresh(model)
            loaded = await self.obtener(model.id)
            return loaded or precio
        if precio.id is None:
            model_s = ServicioProveedorModel(servicio_id=precio.servicio_id)
            self.session.add(model_s)
        else:
            result = await self.session.execute(select(ServicioProveedorModel).where(ServicioProveedorModel.id == precio.id))
            model_s = result.scalar_one()
        if precio.es_principal:
            await self.session.execute(
                ServicioProveedorModel.__table__.update()
                .where(ServicioProveedorModel.servicio_id == precio.servicio_id)
                .values(es_principal=False)
            )
        model_s.proveedor_id = precio.proveedor_id
        model_s.precio_compra = precio.precio_compra
        model_s.es_principal = precio.es_principal
        await self.session.commit()
        await self.session.refresh(model_s)
        loaded = await self.obtener(model_s.id)
        return loaded or precio

    async def eliminar(self, relacion_id: int) -> bool:
        result = await self.session.execute(delete(ProductoProveedorModel).where(ProductoProveedorModel.id == relacion_id))
        if result.rowcount:
            await self.session.commit()
            return True
        result = await self.session.execute(delete(ServicioProveedorModel).where(ServicioProveedorModel.id == relacion_id))
        await self.session.commit()
        return result.rowcount > 0
