"""Adaptador SQLAlchemy del repositorio de notas de crédito de proveedor.

Las tablas propias se consultan aquí. La compra se lee por compras.public y el número de compra en lote.
Proveedores, bodegas, productos, tipos de crédito y usuarios se leen con table() de solo lectura (igual que compras).
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, LargeBinary, String, case, cast, column, func, literal, or_, select, table, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.inventario.domain.entities import TipoImpuesto
from app.modules.notas_credito_proveedor.application.dto import ContextoTenant, ItemRegistro, NotaCreditoRegistro
from app.modules.notas_credito_proveedor.application.ports.repositorios import (
    DatosEmpresa,
    FiltrosNc,
    NombresNc,
    ReasignacionNc,
    ResumenNc,
    TotalesNc,
)
from app.modules.notas_credito_proveedor.domain.exceptions import (
    NcFiltroInvalido,
    NcNoEncontrada,
    NcNumeroDuplicado,
)
from app.modules.notas_credito_proveedor.infrastructure.persistence.models import (
    NotaCreditoAplicacionModel,
    NotaCreditoCuotaModel,
    NotaCreditoItemModel,
    NotaCreditoProveedorModel,
    NotaCreditoReasignacionModel,
)
from app.shared.domain.dinero import CERO, redondear
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

ESTADO_ANULADA = "ANULADA"
INDICE_NUMERO_UNICO = "uq_notas_credito_proveedor_numero_vigente"

_proveedores = table("proveedores", column("id"), column("empresa_id"), column("punto_emision_id"),
                     column("identificacion"), column("nombres"), column("activo"))
_productos = table("productos", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                   column("codigo"), column("nombre"), column("tipo_impuesto"), column("aplica_inventario"))
_servicios = table("servicios", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                   column("codigo"), column("nombre"), column("tipo_impuesto"))
_bodegas = table("bodegas", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                 column("nombre"))
_usuarios = table("usuarios", column("id"), column("nombre_completo"))
_empresas = table("empresas", column("id"), column("nombre"), column("ruc"), column("direccion"), column("logo", LargeBinary))


def _a_registro(modelo: NotaCreditoProveedorModel, con_detalle: bool = True) -> NotaCreditoRegistro:
    return NotaCreditoRegistro(
        id=modelo.id,
        empresa_id=modelo.empresa_id,
        punto_emision_id=modelo.punto_emision_id,
        usuario_id=modelo.usuario_id,
        numero=modelo.numero,
        compra_id=modelo.compra_id,
        proveedor_id=modelo.proveedor_id,
        tipo=modelo.tipo,
        estado=modelo.estado,
        fecha_emision=modelo.fecha_emision,
        motivo_codigo=modelo.motivo_codigo,
        motivo=modelo.motivo,
        observacion=modelo.observacion,
        numero_autorizacion=modelo.numero_autorizacion,
        clave_acceso=modelo.clave_acceso,
        subtotal_15=modelo.subtotal_15,
        subtotal_5=modelo.subtotal_5,
        subtotal_0=modelo.subtotal_0,
        subtotal_objeto=modelo.subtotal_objeto,
        subtotal_exento=modelo.subtotal_exento,
        iva_15=modelo.iva_15,
        iva_5=modelo.iva_5,
        ice=modelo.ice,
        irbpnr=modelo.irbpnr,
        descuento=modelo.descuento,
        total=modelo.total,
        inventario_egresado_en=modelo.inventario_egresado_en,
        aplicado_en=modelo.aplicado_en,
        procesado_en=modelo.procesado_en,
        procesado_por=modelo.procesado_por,
        motivo_anulacion=modelo.motivo_anulacion,
        anulado_en=modelo.anulado_en,
        anulado_por=modelo.anulado_por,
        creado_por=modelo.creado_por,
        creado_en=modelo.creado_en,
        actualizado_por=modelo.actualizado_por,
        actualizado_en=modelo.actualizado_en,
        eliminado_por=modelo.eliminado_por,
        eliminado_en=modelo.eliminado_en,
        items=[] if not con_detalle else [
            ItemRegistro(
                id=i.id,
                compra_item_id=i.compra_item_id,
                producto_id=i.producto_id,
                servicio_id=i.servicio_id,
                bodega_id=i.bodega_id,
                descripcion=i.descripcion,
                cantidad=i.cantidad,
                precio_unitario=i.precio_unitario,
                descuento_porcentaje=i.descuento_porcentaje,
                tipo_impuesto=i.tipo_impuesto.value,
                subtotal=i.subtotal,
                iva_amount=i.iva_amount,
                total=i.total,
                movimiento_inventario_id=i.movimiento_inventario_id,
                inventario_egresado_en=i.inventario_egresado_en,
            )
            for i in modelo.items
        ],
    )


_CAMPOS_CABECERA = (
    "empresa_id", "punto_emision_id", "usuario_id", "numero", "compra_id", "proveedor_id", "tipo", "estado",
    "fecha_emision", "motivo_codigo", "motivo", "observacion", "numero_autorizacion", "clave_acceso",
    "subtotal_15", "subtotal_5", "subtotal_0", "subtotal_objeto", "subtotal_exento", "iva_15", "iva_5", "ice",
    "irbpnr", "descuento", "total", "inventario_egresado_en", "aplicado_en", "procesado_en", "procesado_por",
    "motivo_anulacion", "anulado_en", "anulado_por", "creado_por", "creado_en", "actualizado_por", "actualizado_en",
    "eliminado_por", "eliminado_en",
)
_CAMPOS_ITEM = (
    "compra_item_id", "producto_id", "servicio_id", "bodega_id", "descripcion", "cantidad", "precio_unitario",
    "descuento_porcentaje", "subtotal", "iva_amount", "total", "movimiento_inventario_id", "inventario_egresado_en",
)


def _volcar_cabecera(modelo: NotaCreditoProveedorModel, registro: NotaCreditoRegistro) -> None:
    for campo in _CAMPOS_CABECERA:
        valor = getattr(registro, campo)
        if campo == "creado_en" and valor is None:
            valor = datetime.now(timezone.utc)
        setattr(modelo, campo, valor)


def _volcar_item(modelo: NotaCreditoItemModel, item: ItemRegistro) -> None:
    for campo in _CAMPOS_ITEM:
        setattr(modelo, campo, getattr(item, campo))
    modelo.tipo_impuesto = TipoImpuesto(item.tipo_impuesto)


def _nuevo_item(item: ItemRegistro) -> NotaCreditoItemModel:
    modelo = NotaCreditoItemModel()
    _volcar_item(modelo, item)
    return modelo


def _aplicado_sql(nc_id_col):
    """Suma de aplicaciones vigentes (no canceladas) de la nota."""
    return func.coalesce(
        select(func.sum(NotaCreditoAplicacionModel.monto))
        .where(
            NotaCreditoAplicacionModel.nota_credito_id == nc_id_col,
            NotaCreditoAplicacionModel.cancelado_en.is_(None),
        )
        .scalar_subquery(),
        CERO,
    )


class SqlAlchemyNcRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base(self, tenant: ContextoTenant):
        return (
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.punto_emision_id == tenant.punto_emision_id,
            NotaCreditoProveedorModel.eliminado_en.is_(None),
        )

    async def _modelo(self, nc_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaCreditoProveedorModel | None:
        stmt = (
            select(NotaCreditoProveedorModel)
            .where(NotaCreditoProveedorModel.id == nc_id, *self._base(tenant))
            .options(selectinload(NotaCreditoProveedorModel.items))
            .execution_options(populate_existing=True)
        )
        if bloquear:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def obtener(self, nc_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaCreditoRegistro | None:
        modelo = await self._modelo(nc_id, tenant, bloquear=bloquear)
        return _a_registro(modelo) if modelo is not None else None

    async def numero_ocupado(
        self, tenant: ContextoTenant, proveedor_id: int, numero: str, excluir_id: int | None
    ) -> bool:
        filtros = [
            *self._base(tenant),
            NotaCreditoProveedorModel.proveedor_id == proveedor_id,
            NotaCreditoProveedorModel.numero == numero,
            NotaCreditoProveedorModel.estado != ESTADO_ANULADA,
        ]
        if excluir_id is not None:
            filtros.append(NotaCreditoProveedorModel.id != excluir_id)
        return (
            await self.session.execute(select(NotaCreditoProveedorModel.id).where(*filtros).limit(1))
        ).first() is not None

    async def insertar(self, registro: NotaCreditoRegistro, tenant: ContextoTenant) -> NotaCreditoRegistro:
        modelo = NotaCreditoProveedorModel()
        _volcar_cabecera(modelo, registro)
        modelo.items = [_nuevo_item(i) for i in registro.items]
        try:
            async with self.session.begin_nested():
                self.session.add(modelo)
                await self.session.flush()
        except IntegrityError as exc:
            if INDICE_NUMERO_UNICO in str(exc.orig):
                raise NcNumeroDuplicado() from exc
            raise
        return await self.obtener(modelo.id, tenant)

    async def reemplazar(self, registro: NotaCreditoRegistro, tenant: ContextoTenant) -> NotaCreditoRegistro:
        modelo = await self._modelo(registro.id, tenant, bloquear=True)
        if modelo is None:
            raise NcNoEncontrada()
        _volcar_cabecera(modelo, registro)
        existentes = {i.id: i for i in modelo.items}
        items: list[NotaCreditoItemModel] = []
        for item in registro.items:
            if item.id is not None and item.id in existentes:
                _volcar_item(existentes[item.id], item)
                items.append(existentes[item.id])
            else:
                items.append(_nuevo_item(item))
        modelo.items = items
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            if INDICE_NUMERO_UNICO in str(exc.orig):
                raise NcNumeroDuplicado() from exc
            raise
        return await self.obtener(registro.id, tenant)

    async def marcar_eliminada(self, nc_id: int, tenant: ContextoTenant) -> None:
        modelo = await self._modelo(nc_id, tenant)
        if modelo is None:
            return
        modelo.eliminado_en = datetime.now(timezone.utc)
        modelo.eliminado_por = tenant.usuario_id
        await self.session.flush()

    # ---------- cuotas y aplicaciones ----------

    async def cantidades_devueltas(
        self, tenant: ContextoTenant, compra_item_ids: list[int], excluir_nc_id: int | None
    ) -> dict[int, Decimal]:
        if not compra_item_ids:
            return {}
        filtros = [
            NotaCreditoItemModel.compra_item_id.in_(compra_item_ids),
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.estado == "PROCESADA",
            NotaCreditoProveedorModel.eliminado_en.is_(None),
        ]
        if excluir_nc_id is not None:
            filtros.append(NotaCreditoProveedorModel.id != excluir_nc_id)
        filas = await self.session.execute(
            select(NotaCreditoItemModel.compra_item_id, func.sum(NotaCreditoItemModel.cantidad))
            .join(NotaCreditoProveedorModel, NotaCreditoProveedorModel.id == NotaCreditoItemModel.nota_credito_id)
            .where(*filtros)
            .group_by(NotaCreditoItemModel.compra_item_id)
        )
        return {fila[0]: Decimal(fila[1]) for fila in filas.all()}

    async def cuotas_descontadas(self, nc_id: int) -> list[tuple[int, Decimal]]:
        filas = await self.session.execute(
            select(NotaCreditoCuotaModel.cuenta_por_pagar_id, NotaCreditoCuotaModel.monto)
            .where(NotaCreditoCuotaModel.nota_credito_id == nc_id)
            .order_by(NotaCreditoCuotaModel.id)
        )
        return [(f[0], f[1]) for f in filas.all()]

    async def aplicaciones_activas(self, nc_id: int) -> list[tuple[int, Decimal]]:
        filas = await self.session.execute(
            select(NotaCreditoAplicacionModel.cuenta_por_pagar_id, NotaCreditoAplicacionModel.monto)
            .where(
                NotaCreditoAplicacionModel.nota_credito_id == nc_id,
                NotaCreditoAplicacionModel.cancelado_en.is_(None),
            )
            .order_by(NotaCreditoAplicacionModel.id)
        )
        return [(f[0], f[1]) for f in filas.all()]

    async def cancelar_aplicaciones(self, nc_id: int, tenant: ContextoTenant, ahora: datetime) -> None:
        await self.session.execute(
            update(NotaCreditoAplicacionModel)
            .where(
                NotaCreditoAplicacionModel.nota_credito_id == nc_id,
                NotaCreditoAplicacionModel.cancelado_en.is_(None),
            )
            .values(cancelado_en=ahora, cancelado_por=tenant.usuario_id)
        )
        await self.session.flush()

    async def registrar_aplicaciones(
        self, nc_id: int, tenant: ContextoTenant, reparto: list[tuple[int, Decimal]], ahora: datetime
    ) -> None:
        for cuota_id, monto in reparto:
            self.session.add(
                NotaCreditoAplicacionModel(
                    nota_credito_id=nc_id,
                    cuenta_por_pagar_id=cuota_id,
                    monto=monto,
                    aplicado_por=tenant.usuario_id,
                    aplicado_en=ahora,
                )
            )
        await self.session.flush()

    async def reemplazar_cuotas(self, nc_id: int, reparto: list[tuple[int, Decimal]]) -> None:
        actuales = (
            await self.session.execute(
                select(NotaCreditoCuotaModel).where(NotaCreditoCuotaModel.nota_credito_id == nc_id)
            )
        ).scalars().all()
        for fila in actuales:
            await self.session.delete(fila)
        await self.session.flush()
        for cuota_id, monto in reparto:
            self.session.add(NotaCreditoCuotaModel(nota_credito_id=nc_id, cuenta_por_pagar_id=cuota_id, monto=monto))
        await self.session.flush()

    async def registrar_reasignacion(
        self, nc_id: int, tenant: ContextoTenant, antes: list[dict], despues: list[dict], ahora: datetime
    ) -> None:
        total_antes = redondear(sum((Decimal(f["monto"]) for f in antes), CERO))
        total_despues = redondear(sum((Decimal(f["monto"]) for f in despues), CERO))
        self.session.add(
            NotaCreditoReasignacionModel(
                nota_credito_id=nc_id,
                antes=antes,
                despues=despues,
                total_antes=total_antes,
                total_despues=total_despues,
                cambiado_por=tenant.usuario_id,
                cambiado_en=ahora,
            )
        )
        await self.session.flush()

    async def historial_reasignaciones(self, nc_id: int) -> list[ReasignacionNc]:
        filas = (
            await self.session.execute(
                select(NotaCreditoReasignacionModel)
                .where(NotaCreditoReasignacionModel.nota_credito_id == nc_id)
                .order_by(NotaCreditoReasignacionModel.cambiado_en.desc(), NotaCreditoReasignacionModel.id.desc())
            )
        ).scalars().all()
        usuarios = await self._nombres_usuarios({f.cambiado_por for f in filas})
        return [
            ReasignacionNc(
                antes=f.antes,
                despues=f.despues,
                total_antes=f.total_antes,
                total_despues=f.total_despues,
                cambiado_por=usuarios.get(f.cambiado_por),
                cambiado_en=f.cambiado_en,
            )
            for f in filas
        ]

    # ---------- listados ----------

    def _expresiones(self) -> dict:
        aplicado = _aplicado_sql(NotaCreditoProveedorModel.id)
        por_aplicar = case(
            (NotaCreditoProveedorModel.estado == "PROCESADA", NotaCreditoProveedorModel.total - aplicado),
            else_=CERO,
        )
        return {
            "aplicado": aplicado,
            "por_aplicar": por_aplicar,
            "proveedor": select(_proveedores.c.nombres).where(_proveedores.c.id == NotaCreditoProveedorModel.proveedor_id).scalar_subquery(),
            "identificacion": select(_proveedores.c.identificacion).where(_proveedores.c.id == NotaCreditoProveedorModel.proveedor_id).scalar_subquery(),
        }

    def _condiciones(self, filtros: FiltrosNc, tenant: ContextoTenant, e: dict) -> list:
        condiciones = list(self._base(tenant))
        if filtros.estado:
            condiciones.append(NotaCreditoProveedorModel.estado == filtros.estado)
        if filtros.tipo:
            condiciones.append(NotaCreditoProveedorModel.tipo == filtros.tipo)
        if filtros.proveedor_id is not None:
            condiciones.append(NotaCreditoProveedorModel.proveedor_id == filtros.proveedor_id)
        if filtros.emision_desde is not None:
            condiciones.append(NotaCreditoProveedorModel.fecha_emision >= filtros.emision_desde)
        if filtros.emision_hasta is not None:
            condiciones.append(NotaCreditoProveedorModel.fecha_emision <= filtros.emision_hasta)
        if filtros.busqueda:
            patron = f"%{filtros.busqueda}%"
            condiciones.append(
                or_(
                    NotaCreditoProveedorModel.numero.ilike(patron),
                    NotaCreditoProveedorModel.proveedor_id.in_(
                        select(_proveedores.c.id).where(
                            _proveedores.c.empresa_id == tenant.empresa_id,
                            or_(_proveedores.c.nombres.ilike(patron), _proveedores.c.identificacion.ilike(patron)),
                        )
                    ),
                )
            )
        if filtros.condiciones:
            subtotal = (
                NotaCreditoProveedorModel.subtotal_15 + NotaCreditoProveedorModel.subtotal_5
                + NotaCreditoProveedorModel.subtotal_0 + NotaCreditoProveedorModel.subtotal_objeto
                + NotaCreditoProveedorModel.subtotal_exento
            )
            lista = construir_lista_blanca(
                CampoFiltro("numero", NotaCreditoProveedorModel.numero, "text"),
                CampoFiltro("proveedor", e["proveedor"], "text"),
                CampoFiltro("identificacion", e["identificacion"], "text"),
                CampoFiltro("fecha_emision", NotaCreditoProveedorModel.fecha_emision, "date"),
                CampoFiltro("fecha_autorizacion", cast(NotaCreditoProveedorModel.procesado_en, Date), "date"),
                CampoFiltro("tipo", NotaCreditoProveedorModel.tipo, "enum", ("VALORADA", "DEVOLUCION")),
                CampoFiltro("subtotal", subtotal, "number"),
                CampoFiltro("iva", NotaCreditoProveedorModel.iva_15 + NotaCreditoProveedorModel.iva_5, "number"),
                CampoFiltro("total", NotaCreditoProveedorModel.total, "number"),
                CampoFiltro("aplicado", e["aplicado"], "number"),
                CampoFiltro("por_aplicar", e["por_aplicar"], "number"),
                CampoFiltro("estado", NotaCreditoProveedorModel.estado, "enum", ("BORRADOR", "PROCESADA", "ANULADA")),
            )
            try:
                condiciones.extend(construir_condiciones(filtros.condiciones, lista))
            except ErrorFiltroAvanzado as exc:
                raise NcFiltroInvalido(str(exc)) from exc
        return condiciones

    async def listar(self, filtros: FiltrosNc, tenant: ContextoTenant) -> tuple[list[ResumenNc], int, TotalesNc]:
        from app.modules.compras.public import numeros_compra  # import diferido

        e = self._expresiones()
        condiciones = self._condiciones(filtros, tenant, e)
        total_filas = (
            await self.session.execute(select(func.count()).select_from(NotaCreditoProveedorModel).where(*condiciones))
        ).scalar_one()
        ids_filtrados = select(NotaCreditoProveedorModel.id).where(*condiciones).subquery()
        en_filtro = NotaCreditoProveedorModel.id.in_(select(ids_filtrados.c.id))

        resumen = (
            select(
                NotaCreditoProveedorModel,
                _proveedores.c.nombres,
                _proveedores.c.identificacion,
                e["aplicado"].label("aplicado"),
                e["por_aplicar"].label("por_aplicar"),
            )
            .select_from(NotaCreditoProveedorModel)
            .join(_proveedores, _proveedores.c.id == NotaCreditoProveedorModel.proveedor_id)
            .where(en_filtro)
            .order_by(*self._orden(filtros.orden))
            .offset((filtros.pagina - 1) * filtros.tamanio)
            .limit(filtros.tamanio)
        )
        filas = (await self.session.execute(resumen)).all()
        numeros = await numeros_compra(self.session, tenant, [f[0].compra_id for f in filas])
        elementos = [
            ResumenNc(
                id=f[0].id,
                registro=_a_registro(f[0], con_detalle=False),
                proveedor_nombre=f[1],
                proveedor_identificacion=f[2],
                compra_numero=numeros.get(f[0].compra_id),
                aplicado=redondear(f[3]),
                por_aplicar=redondear(f[4]),
            )
            for f in filas
        ]

        subtotal = (
            NotaCreditoProveedorModel.subtotal_15 + NotaCreditoProveedorModel.subtotal_5
            + NotaCreditoProveedorModel.subtotal_0 + NotaCreditoProveedorModel.subtotal_objeto
            + NotaCreditoProveedorModel.subtotal_exento
        )
        totales_stmt = select(
            func.coalesce(func.sum(subtotal), 0),
            func.coalesce(func.sum(NotaCreditoProveedorModel.subtotal_15 + NotaCreditoProveedorModel.subtotal_5), 0),
            func.coalesce(func.sum(NotaCreditoProveedorModel.subtotal_0), 0),
            func.coalesce(func.sum(NotaCreditoProveedorModel.iva_15 + NotaCreditoProveedorModel.iva_5), 0),
            func.coalesce(func.sum(NotaCreditoProveedorModel.total), 0),
            func.coalesce(func.sum(e["aplicado"]), 0),
            func.coalesce(func.sum(e["por_aplicar"]), 0),
        ).select_from(NotaCreditoProveedorModel).where(en_filtro)
        t = (await self.session.execute(totales_stmt)).one()
        totales = TotalesNc(
            subtotal=redondear(t[0]),
            imponible=redondear(t[1]),
            imponible_0=redondear(t[2]),
            iva=redondear(t[3]),
            total=redondear(t[4]),
            aplicado=redondear(t[5]),
            por_aplicar=redondear(t[6]),
        )
        return elementos, total_filas, totales

    def _orden(self, orden: str):
        campos = {
            "fecha_emision": NotaCreditoProveedorModel.fecha_emision,
            "numero": NotaCreditoProveedorModel.numero,
            "total": NotaCreditoProveedorModel.total,
            "estado": NotaCreditoProveedorModel.estado,
        }
        descendente = orden.startswith("-")
        nombre = orden[1:] if descendente else orden
        campo = campos.get(nombre, NotaCreditoProveedorModel.fecha_emision)
        return [campo.desc() if descendente else campo.asc(), NotaCreditoProveedorModel.id.desc()]

    async def auditoria(self, filtros: FiltrosNc, tenant: ContextoTenant) -> tuple[list[dict], int]:
        condiciones = [
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.punto_emision_id == tenant.punto_emision_id,
        ]
        if filtros.busqueda:
            condiciones.append(NotaCreditoProveedorModel.numero.ilike(f"%{filtros.busqueda}%"))
        total = (
            await self.session.execute(select(func.count()).select_from(NotaCreditoProveedorModel).where(*condiciones))
        ).scalar_one()
        modelos = (
            await self.session.execute(
                select(NotaCreditoProveedorModel)
                .where(*condiciones)
                .order_by(NotaCreditoProveedorModel.id.desc())
                .offset((filtros.pagina - 1) * filtros.tamanio)
                .limit(filtros.tamanio)
            )
        ).scalars().all()
        ids = {uid for m in modelos for uid in (m.creado_por, m.actualizado_por, m.eliminado_por) if uid is not None}
        nombres = await self._nombres_usuarios(ids)
        filas = [
            {
                "id": m.id,
                "numero": m.numero,
                "estado": m.estado,
                "creado_por": nombres.get(m.creado_por),
                "creado_en": m.creado_en,
                "actualizado_por": nombres.get(m.actualizado_por),
                "actualizado_en": m.actualizado_en,
                "eliminado_por": nombres.get(m.eliminado_por),
                "eliminado_en": m.eliminado_en,
            }
            for m in modelos
        ]
        return filas, total

    async def _nombres_usuarios(self, ids: set[int]) -> dict[int, str]:
        if not ids:
            return {}
        stmt = select(_usuarios.c.id, _usuarios.c.nombre_completo).where(_usuarios.c.id.in_(ids))
        return {fila[0]: fila[1] for fila in (await self.session.execute(stmt)).all()}

    async def nombres(self, tenant: ContextoTenant, registro: NotaCreditoRegistro) -> NombresNc:
        from app.modules.compras.public import obtener_compra_ref  # import diferido

        proveedor = (
            await self.session.execute(
                select(_proveedores.c.nombres, _proveedores.c.identificacion).where(
                    _proveedores.c.id == registro.proveedor_id,
                    _proveedores.c.empresa_id == tenant.empresa_id,
                )
            )
        ).first()
        compra = await obtener_compra_ref(self.session, tenant, registro.compra_id)
        bodega_ids = {i.bodega_id for i in registro.items if i.bodega_id is not None}
        bodegas: dict[int, str] = {}
        for bid in bodega_ids:
            nombre = (await self.session.execute(select(_bodegas.c.nombre).where(_bodegas.c.id == bid))).scalar_one_or_none()
            if nombre is not None:
                bodegas[bid] = nombre
        inventario: dict[int, bool] = {}
        for pid in {i.producto_id for i in registro.items if i.producto_id is not None}:
            aplica = (await self.session.execute(select(_productos.c.aplica_inventario).where(_productos.c.id == pid))).scalar_one_or_none()
            inventario[pid] = bool(aplica)
        usuarios_ids = {
            uid for uid in (
                tenant.usuario_id, registro.creado_por, registro.actualizado_por, registro.procesado_por,
                registro.anulado_por, registro.eliminado_por,
            ) if uid is not None
        }
        return NombresNc(
            proveedor_nombre=proveedor[0] if proveedor else None,
            proveedor_identificacion=proveedor[1] if proveedor else None,
            compra_numero=compra.numero_documento if compra else None,
            compra_fecha=compra.fecha_emision if compra else None,
            bodegas=bodegas,
            usuarios=await self._nombres_usuarios(usuarios_ids),
            producto_inventario=inventario,
        )

    async def nombre_usuario(self, usuario_id: int) -> str | None:
        return (await self._nombres_usuarios({usuario_id})).get(usuario_id)

    async def datos_empresa(self, tenant: ContextoTenant) -> DatosEmpresa:
        fila = (
            await self.session.execute(
                select(_empresas.c.nombre, _empresas.c.ruc, _empresas.c.direccion, _empresas.c.logo).where(
                    _empresas.c.id == tenant.empresa_id
                )
            )
        ).one()
        return DatosEmpresa(nombre=fila[0], ruc=fila[1], direccion=fila[2] or "", logo=fila[3])

    async def confirmar(self) -> None:
        await self.session.commit()

