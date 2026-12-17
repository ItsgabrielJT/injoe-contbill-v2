"""Adaptador SQLAlchemy del repositorio de notas de venta en compras. Único lugar con consultas a la BD de estas notas.

Las lecturas de proveedores, productos, servicios, bodegas, catálogos, empresas y usuarios usan `table()` de solo lectura
(igual que compras) y siempre filtran por empresa_id y punto_emision_id del tenant.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, LargeBinary, String, case, cast, column, distinct, func, literal, or_, select, table, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.inventario.domain.entities import TipoImpuesto
from app.modules.notas_venta_compra.application.dto import ContextoTenant, ItemRegistro, NotaRegistro
from app.modules.notas_venta_compra.application.ports.repositorios import (
    DatosEmpresa,
    FiltrosNotas,
    NombresNota,
    ResumenNota,
    TotalesNotas,
)
from app.modules.notas_venta_compra.domain.exceptions import (
    NotaFiltroInvalido,
    NotaNoEncontrada,
    NotaNumeroDuplicado,
    NotaReferenciaInvalida,
)
from app.modules.notas_venta_compra.infrastructure.persistence.models import (
    NotaVentaCompraItemModel,
    NotaVentaCompraModel,
)
from app.shared.domain.dinero import CERO, redondear
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

ESTADO_ANULADA = "ANULADA"
TIPO_DOCUMENTO_NVC = "NVC"
INDICE_NUMERO_UNICO = "uq_notas_venta_compra_numero_proveedor_vigente"

_proveedores = table("proveedores", column("id"), column("empresa_id"), column("punto_emision_id"),
                     column("identificacion"), column("nombres"), column("activo"))
_productos = table("productos", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                   column("codigo"), column("nombre"), column("tipo_impuesto"), column("aplica_inventario"))
_servicios = table("servicios", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                   column("codigo"), column("nombre"), column("tipo_impuesto"))
_bodegas = table("bodegas", column("id"), column("empresa_id"), column("punto_emision_id"), column("activo"),
                 column("nombre"))
_tipos_credito = table("tipos_credito", column("id"), column("empresa_id"), column("punto_emision_id"),
                       column("nombre"), column("activo"), column("eliminado_en"), column("aplica_compra"))
_formas_pago = table("formas_pago", column("id"), column("empresa_id"), column("punto_emision_id"),
                     column("nombre"), column("activo"), column("aplica_compra"), column("eliminado_en"))
_productos_proveedores = table("productos_proveedores", column("producto_id"), column("proveedor_id"),
                               column("precio_compra"), column("es_principal"), column("creado_en"), column("actualizado_en"))
_servicios_proveedores = table("servicios_proveedores", column("servicio_id"), column("proveedor_id"),
                               column("precio_compra"), column("es_principal"), column("creado_en"), column("actualizado_en"))
_empresas = table("empresas", column("id"), column("nombre"), column("ruc"), column("direccion"), column("logo", LargeBinary))
_usuarios = table("usuarios", column("id"), column("nombre_completo"))


def _a_registro(modelo: NotaVentaCompraModel, con_detalle: bool = True) -> NotaRegistro:
    return NotaRegistro(
        id=modelo.id,
        empresa_id=modelo.empresa_id,
        punto_emision_id=modelo.punto_emision_id,
        usuario_id=modelo.usuario_id,
        numero_nota=modelo.numero_nota,
        proveedor_id=modelo.proveedor_id,
        estado=modelo.estado,
        fecha_emision=modelo.fecha_emision,
        fecha_vencimiento=modelo.fecha_vencimiento,
        fecha_pago=modelo.fecha_pago,
        tipo_credito_id=modelo.tipo_credito_id,
        bodega_id=modelo.bodega_id,
        forma_pago_id=modelo.forma_pago_id,
        numero_autorizacion=modelo.numero_autorizacion,
        fecha_autorizacion_sri=modelo.fecha_autorizacion_sri,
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
        notas=modelo.notas,
        inventario_ingresado_en=modelo.inventario_ingresado_en,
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
                producto_id=i.producto_id,
                servicio_id=i.servicio_id,
                bodega_id=i.bodega_id,
                codigo=i.codigo,
                descripcion=i.descripcion,
                cantidad=i.cantidad,
                precio_unitario=i.precio_unitario,
                descuento_porcentaje=i.descuento_porcentaje,
                tipo_impuesto=i.tipo_impuesto.value,
                subtotal=i.subtotal,
                iva_amount=i.iva_amount,
                total=i.total,
                movimiento_inventario_id=i.movimiento_inventario_id,
                inventario_ingresado_en=i.inventario_ingresado_en,
            )
            for i in modelo.items
        ],
    )


_CAMPOS_CABECERA = (
    "empresa_id", "punto_emision_id", "usuario_id", "numero_nota", "proveedor_id", "estado", "fecha_emision",
    "fecha_vencimiento", "fecha_pago", "tipo_credito_id", "bodega_id", "forma_pago_id",
    "numero_autorizacion", "fecha_autorizacion_sri", "subtotal_15", "subtotal_5", "subtotal_0", "subtotal_objeto",
    "subtotal_exento", "iva_15", "iva_5", "ice", "irbpnr", "descuento", "total", "notas",
    "inventario_ingresado_en", "procesado_en", "procesado_por", "motivo_anulacion", "anulado_en", "anulado_por",
    "creado_por", "creado_en", "actualizado_por", "actualizado_en", "eliminado_por", "eliminado_en",
)
_CAMPOS_ITEM = (
    "producto_id", "servicio_id", "bodega_id", "codigo", "descripcion", "cantidad", "precio_unitario",
    "descuento_porcentaje", "subtotal", "iva_amount", "total", "movimiento_inventario_id", "inventario_ingresado_en",
)


def _volcar_cabecera(modelo: NotaVentaCompraModel, registro: NotaRegistro) -> None:
    for campo in _CAMPOS_CABECERA:
        valor = getattr(registro, campo)
        if campo == "creado_en" and valor is None:
            valor = datetime.now(timezone.utc)
        setattr(modelo, campo, valor)


def _volcar_item(modelo: NotaVentaCompraItemModel, item: ItemRegistro) -> None:
    for campo in _CAMPOS_ITEM:
        setattr(modelo, campo, getattr(item, campo))
    modelo.tipo_impuesto = TipoImpuesto(item.tipo_impuesto)


def _nuevo_item(item: ItemRegistro) -> NotaVentaCompraItemModel:
    modelo = NotaVentaCompraItemModel()
    _volcar_item(modelo, item)
    return modelo


def _porcentaje_sql(nota_id_col):
    """Tarifa de la nota en SQL: la tarifa si todas las líneas comparten impuesto, MIXTO si no."""
    cantidad = select(func.count(distinct(NotaVentaCompraItemModel.tipo_impuesto))).where(
        NotaVentaCompraItemModel.nota_venta_compra_id == nota_id_col
    ).scalar_subquery()
    primero = select(cast(NotaVentaCompraItemModel.tipo_impuesto, String)).where(
        NotaVentaCompraItemModel.nota_venta_compra_id == nota_id_col
    ).limit(1).scalar_subquery()
    return func.coalesce(
        func.nullif(
            case(
                (cantidad > 1, "MIXTO"),
                (primero == "15", "15%"),
                (primero == "5", "5%"),
                (primero == "0", "0%"),
                (primero == "no_objeto", "NO OBJETO"),
                (primero == "exento_iva", "EXENTO"),
                else_="",
            ),
            "",
        ),
        "",
    )


def _stock_sql():
    """Columna STOCK: PENDIENTE si quedan productos por ingresar, INGRESADO si ya hay ingreso, vacío si no aplica."""
    pendientes = (
        select(func.count())
        .select_from(NotaVentaCompraItemModel)
        .join(_productos, _productos.c.id == NotaVentaCompraItemModel.producto_id)
        .where(
            NotaVentaCompraItemModel.nota_venta_compra_id == NotaVentaCompraModel.id,
            NotaVentaCompraItemModel.movimiento_inventario_id.is_(None),
            _productos.c.aplica_inventario.is_(True),
        )
        .scalar_subquery()
    )
    ingresados = (
        select(func.count())
        .select_from(NotaVentaCompraItemModel)
        .where(
            NotaVentaCompraItemModel.nota_venta_compra_id == NotaVentaCompraModel.id,
            NotaVentaCompraItemModel.movimiento_inventario_id.is_not(None),
        )
        .scalar_subquery()
    )
    return case(
        (NotaVentaCompraModel.estado != "PROCESADA", literal("")),
        (pendientes > 0, literal("PENDIENTE")),
        (ingresados > 0, literal("INGRESADO")),
        else_=literal(""),
    )


class SqlAlchemyNotaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base(self, tenant: ContextoTenant):
        return (
            NotaVentaCompraModel.empresa_id == tenant.empresa_id,
            NotaVentaCompraModel.punto_emision_id == tenant.punto_emision_id,
            NotaVentaCompraModel.eliminado_en.is_(None),
        )

    async def _modelo(self, nota_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaVentaCompraModel | None:
        stmt = (
            select(NotaVentaCompraModel)
            .where(NotaVentaCompraModel.id == nota_id, *self._base(tenant))
            .options(selectinload(NotaVentaCompraModel.items))
            .execution_options(populate_existing=True)
        )
        if bloquear:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def obtener(self, nota_id: int, tenant: ContextoTenant, *, bloquear: bool = False) -> NotaRegistro | None:
        modelo = await self._modelo(nota_id, tenant, bloquear=bloquear)
        return _a_registro(modelo) if modelo is not None else None

    async def numero_ocupado(
        self, tenant: ContextoTenant, proveedor_id: int, numero: str, excluir_id: int | None
    ) -> bool:
        filtros = [
            *self._base(tenant),
            NotaVentaCompraModel.proveedor_id == proveedor_id,
            NotaVentaCompraModel.numero_nota == numero,
            NotaVentaCompraModel.estado != ESTADO_ANULADA,
        ]
        if excluir_id is not None:
            filtros.append(NotaVentaCompraModel.id != excluir_id)
        return (await self.session.execute(select(NotaVentaCompraModel.id).where(*filtros).limit(1))).first() is not None

    async def _existe(self, tabla, condiciones: list, tenant: ContextoTenant, con_punto: bool = True) -> bool:
        filtros = [tabla.c.empresa_id == tenant.empresa_id] if "empresa_id" in tabla.c else []
        if con_punto and "punto_emision_id" in tabla.c:
            filtros.append(tabla.c.punto_emision_id == tenant.punto_emision_id)
        stmt = select(tabla.c.id).where(*filtros, *condiciones).limit(1)
        return (await self.session.execute(stmt)).first() is not None

    async def validar_referencias(self, tenant: ContextoTenant, registro: NotaRegistro) -> None:
        """Proveedor, bodegas, productos, servicios, crédito y forma de pago: mismo tenant y activos."""
        activo = lambda t: t.c.activo.is_(True)  # noqa: E731
        if not await self._existe(_proveedores, [_proveedores.c.id == registro.proveedor_id, activo(_proveedores)], tenant):
            raise NotaReferenciaInvalida("PROVEEDOR NO VÁLIDO O INACTIVO")
        if registro.tipo_credito_id is not None and not await self._existe(
            _tipos_credito,
            [_tipos_credito.c.id == registro.tipo_credito_id, activo(_tipos_credito), _tipos_credito.c.eliminado_en.is_(None)],
            tenant,
        ):
            raise NotaReferenciaInvalida("TIPO DE CRÉDITO NO VÁLIDO O INACTIVO")
        if registro.forma_pago_id is not None and not await self._existe(
            _formas_pago, [_formas_pago.c.id == registro.forma_pago_id, activo(_formas_pago), _formas_pago.c.eliminado_en.is_(None)], tenant
        ):
            raise NotaReferenciaInvalida("FORMA DE PAGO NO VÁLIDA O INACTIVA")
        bodegas = {registro.bodega_id} | {i.bodega_id for i in registro.items}
        for bodega_id in sorted(b for b in bodegas if b is not None):
            if not await self._existe(_bodegas, [_bodegas.c.id == bodega_id, activo(_bodegas)], tenant):
                raise NotaReferenciaInvalida("BODEGA NO VÁLIDA O INACTIVA")
        for item in registro.items:
            if item.producto_id is not None:
                if not await self._existe(_productos, [_productos.c.id == item.producto_id, activo(_productos)], tenant):
                    raise NotaReferenciaInvalida("PRODUCTO NO VÁLIDO O INACTIVO")
            elif item.servicio_id is not None:
                if not await self._existe(_servicios, [_servicios.c.id == item.servicio_id, activo(_servicios)], tenant):
                    raise NotaReferenciaInvalida("SERVICIO NO VÁLIDO O INACTIVO")

    async def insertar(self, registro: NotaRegistro, tenant: ContextoTenant) -> NotaRegistro:
        modelo = NotaVentaCompraModel()
        _volcar_cabecera(modelo, registro)
        modelo.items = [_nuevo_item(i) for i in registro.items]
        try:
            async with self.session.begin_nested():
                self.session.add(modelo)
                await self.session.flush()
        except IntegrityError as exc:
            if INDICE_NUMERO_UNICO in str(exc.orig):
                raise NotaNumeroDuplicado() from exc
            raise
        return await self.obtener(modelo.id, tenant)

    async def reemplazar(self, registro: NotaRegistro, tenant: ContextoTenant) -> NotaRegistro:
        """Actualiza cabecera; las líneas existentes se actualizan en su lugar (mismo id, mismo vínculo de inventario)."""
        modelo = await self._modelo(registro.id, tenant, bloquear=True)
        if modelo is None:
            raise NotaNoEncontrada()
        _volcar_cabecera(modelo, registro)
        existentes = {i.id: i for i in modelo.items}
        items: list[NotaVentaCompraItemModel] = []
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
                raise NotaNumeroDuplicado() from exc
            raise
        return await self.obtener(registro.id, tenant)

    async def marcar_eliminada(self, nota_id: int, tenant: ContextoTenant) -> None:
        modelo = await self._modelo(nota_id, tenant)
        if modelo is None:
            return
        modelo.eliminado_en = datetime.now(timezone.utc)
        modelo.eliminado_por = tenant.usuario_id
        await self.session.flush()

    async def _subconsulta_saldos(self):
        from app.modules.cuentas_por_pagar.public import subconsulta_saldos  # import diferido

        return subconsulta_saldos(TIPO_DOCUMENTO_NVC)

    def _expresiones(self, saldos) -> dict:
        """Expresiones correlacionadas por nota: usadas para filtrar, ordenar y mostrar."""
        pagado = func.coalesce(
            select(saldos.c.pagado).where(saldos.c.documento_id == NotaVentaCompraModel.id).scalar_subquery(), CERO
        )
        # SALDO = TOTAL - PAGADO, solo en PROCESADA (borradores y anuladas no tienen saldo por pagar).
        saldo = case(
            (NotaVentaCompraModel.estado == "PROCESADA", NotaVentaCompraModel.total - pagado),
            else_=CERO,
        )
        return {
            "pagado": pagado,
            "saldo": saldo,
            "porcentaje": _porcentaje_sql(NotaVentaCompraModel.id),
            "proveedor": select(_proveedores.c.nombres).where(_proveedores.c.id == NotaVentaCompraModel.proveedor_id).scalar_subquery(),
            "identificacion": select(_proveedores.c.identificacion).where(_proveedores.c.id == NotaVentaCompraModel.proveedor_id).scalar_subquery(),
            "tipo_credito": select(_tipos_credito.c.nombre).where(_tipos_credito.c.id == NotaVentaCompraModel.tipo_credito_id).scalar_subquery(),
            "stock": _stock_sql(),
        }

    def _condiciones(self, filtros: FiltrosNotas, tenant: ContextoTenant, saldos) -> list:
        condiciones = list(self._base(tenant))
        if filtros.estado:
            condiciones.append(NotaVentaCompraModel.estado == filtros.estado)
        if filtros.proveedor_id is not None:
            condiciones.append(NotaVentaCompraModel.proveedor_id == filtros.proveedor_id)
        if filtros.emision_desde is not None:
            condiciones.append(NotaVentaCompraModel.fecha_emision >= filtros.emision_desde)
        if filtros.emision_hasta is not None:
            condiciones.append(NotaVentaCompraModel.fecha_emision <= filtros.emision_hasta)
        if filtros.busqueda:
            patron = f"%{filtros.busqueda}%"
            condiciones.append(
                or_(
                    NotaVentaCompraModel.numero_nota.ilike(patron),
                    NotaVentaCompraModel.proveedor_id.in_(
                        select(_proveedores.c.id).where(
                            _proveedores.c.empresa_id == tenant.empresa_id,
                            or_(_proveedores.c.nombres.ilike(patron), _proveedores.c.identificacion.ilike(patron)),
                        )
                    ),
                )
            )
        if filtros.condiciones:
            e = self._expresiones(saldos)
            subtotal = (
                NotaVentaCompraModel.subtotal_15 + NotaVentaCompraModel.subtotal_5 + NotaVentaCompraModel.subtotal_0
                + NotaVentaCompraModel.subtotal_objeto + NotaVentaCompraModel.subtotal_exento
            )
            lista = construir_lista_blanca(
                CampoFiltro("numero", NotaVentaCompraModel.numero_nota, "text"),
                CampoFiltro("proveedor", e["proveedor"], "text"),
                CampoFiltro("identificacion", e["identificacion"], "text"),
                CampoFiltro("fecha_emision", NotaVentaCompraModel.fecha_emision, "date"),
                CampoFiltro("fecha_autorizacion", cast(NotaVentaCompraModel.fecha_autorizacion_sri, Date), "date"),
                CampoFiltro("tipo_credito", e["tipo_credito"], "text"),
                CampoFiltro("subtotal", subtotal, "number"),
                CampoFiltro("descuento", NotaVentaCompraModel.descuento, "number"),
                CampoFiltro("total", NotaVentaCompraModel.total, "number"),
                CampoFiltro("pagado", e["pagado"], "number"),
                CampoFiltro("saldo", e["saldo"], "number"),
                CampoFiltro("stock", e["stock"], "text"),
                CampoFiltro("estado", NotaVentaCompraModel.estado, "enum", ("BORRADOR", "PROCESADA", "ANULADA")),
            )
            try:
                condiciones.extend(construir_condiciones(filtros.condiciones, lista))
            except ErrorFiltroAvanzado as exc:
                raise NotaFiltroInvalido(str(exc)) from exc
        return condiciones

    async def listar(
        self, filtros: FiltrosNotas, tenant: ContextoTenant
    ) -> tuple[list[ResumenNota], int, TotalesNotas]:
        saldos = await self._subconsulta_saldos()
        condiciones = self._condiciones(filtros, tenant, saldos)
        e = self._expresiones(saldos)

        total_filas = (
            await self.session.execute(select(func.count()).select_from(NotaVentaCompraModel).where(*condiciones))
        ).scalar_one()
        ids_filtrados = select(NotaVentaCompraModel.id).where(*condiciones).subquery()
        en_filtro = NotaVentaCompraModel.id.in_(select(ids_filtrados.c.id))

        resumen = (
            select(
                NotaVentaCompraModel,
                _proveedores.c.nombres,
                _proveedores.c.identificacion,
                e["porcentaje"].label("porcentaje"),
                e["pagado"].label("pagado"),
                e["saldo"].label("saldo"),
                e["stock"].label("stock"),
            )
            .select_from(NotaVentaCompraModel)
            .join(_proveedores, _proveedores.c.id == NotaVentaCompraModel.proveedor_id)
            .where(en_filtro)
            .order_by(*self._orden(filtros.orden))
            .offset((filtros.pagina - 1) * filtros.tamanio)
            .limit(filtros.tamanio)
        )
        filas = (await self.session.execute(resumen)).all()
        elementos = [
            ResumenNota(
                id=f[0].id,
                registro=_a_registro(f[0], con_detalle=False),
                proveedor_nombre=f[1],
                proveedor_identificacion=f[2],
                porcentaje=f[3] or "",
                pagado=redondear(f[4]),
                saldo=redondear(f[5]),
                stock=f[6] or "",
            )
            for f in filas
        ]

        subtotal = (
            NotaVentaCompraModel.subtotal_15 + NotaVentaCompraModel.subtotal_5 + NotaVentaCompraModel.subtotal_0
            + NotaVentaCompraModel.subtotal_objeto + NotaVentaCompraModel.subtotal_exento
        )
        totales_stmt = select(
            func.coalesce(func.sum(subtotal), 0),
            func.coalesce(func.sum(NotaVentaCompraModel.subtotal_15 + NotaVentaCompraModel.subtotal_5), 0),
            func.coalesce(func.sum(NotaVentaCompraModel.subtotal_0), 0),
            func.coalesce(func.sum(NotaVentaCompraModel.iva_15 + NotaVentaCompraModel.iva_5), 0),
            func.coalesce(func.sum(NotaVentaCompraModel.total), 0),
            func.coalesce(func.sum(e["pagado"]), 0),
            func.coalesce(func.sum(e["saldo"]), 0),
            func.coalesce(func.sum(NotaVentaCompraModel.descuento), 0),
        ).select_from(NotaVentaCompraModel).where(en_filtro)
        t = (await self.session.execute(totales_stmt)).one()
        totales = TotalesNotas(
            subtotal=redondear(t[0]),
            imponible=redondear(t[1]),
            imponible_0=redondear(t[2]),
            iva=redondear(t[3]),
            total=redondear(t[4]),
            pagado=redondear(t[5]),
            saldo=redondear(t[6]),
            descuento=redondear(t[7]),
        )
        return elementos, total_filas, totales

    async def auditoria(self, filtros: FiltrosNotas, tenant: ContextoTenant) -> tuple[list[dict], int]:
        """Auditoría de todas las notas del punto, incluidas las eliminadas lógicamente."""
        condiciones = [
            NotaVentaCompraModel.empresa_id == tenant.empresa_id,
            NotaVentaCompraModel.punto_emision_id == tenant.punto_emision_id,
        ]
        if filtros.busqueda:
            condiciones.append(NotaVentaCompraModel.numero_nota.ilike(f"%{filtros.busqueda}%"))
        total = (
            await self.session.execute(select(func.count()).select_from(NotaVentaCompraModel).where(*condiciones))
        ).scalar_one()
        modelos = (
            await self.session.execute(
                select(NotaVentaCompraModel)
                .where(*condiciones)
                .order_by(NotaVentaCompraModel.id.desc())
                .offset((filtros.pagina - 1) * filtros.tamanio)
                .limit(filtros.tamanio)
            )
        ).scalars().all()
        ids = {
            uid
            for m in modelos
            for uid in (m.creado_por, m.actualizado_por, m.eliminado_por)
            if uid is not None
        }
        nombres = await self._nombres_usuarios(ids)
        filas = [
            {
                "id": m.id,
                "numero_nota": m.numero_nota,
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

    def _orden(self, orden: str):
        campos = {
            "fecha_emision": NotaVentaCompraModel.fecha_emision,
            "numero": NotaVentaCompraModel.numero_nota,
            "total": NotaVentaCompraModel.total,
            "estado": NotaVentaCompraModel.estado,
        }
        descendente = orden.startswith("-")
        nombre = orden[1:] if descendente else orden
        campo = campos.get(nombre, NotaVentaCompraModel.fecha_emision)
        return [campo.desc() if descendente else campo.asc(), NotaVentaCompraModel.id.desc()]

    async def nombres(self, tenant: ContextoTenant, registro: NotaRegistro) -> NombresNota:
        proveedor = (
            await self.session.execute(
                select(_proveedores.c.nombres, _proveedores.c.identificacion).where(
                    _proveedores.c.id == registro.proveedor_id,
                    _proveedores.c.empresa_id == tenant.empresa_id,
                )
            )
        ).first()
        bodega_ids = {registro.bodega_id} | {i.bodega_id for i in registro.items}
        bodegas = {}
        for bid in [b for b in bodega_ids if b is not None]:
            nombre = (
                await self.session.execute(select(_bodegas.c.nombre).where(_bodegas.c.id == bid))
            ).scalar_one_or_none()
            if nombre is not None:
                bodegas[bid] = nombre
        credito = None
        if registro.tipo_credito_id is not None:
            credito = (
                await self.session.execute(select(_tipos_credito.c.nombre).where(_tipos_credito.c.id == registro.tipo_credito_id))
            ).scalar_one_or_none()
        forma = None
        if registro.forma_pago_id is not None:
            forma = (
                await self.session.execute(select(_formas_pago.c.nombre).where(_formas_pago.c.id == registro.forma_pago_id))
            ).scalar_one_or_none()
        inventario = {}
        for pid in [i.producto_id for i in registro.items if i.producto_id is not None]:
            aplica = (
                await self.session.execute(select(_productos.c.aplica_inventario).where(_productos.c.id == pid))
            ).scalar_one_or_none()
            inventario[pid] = bool(aplica)
        usuarios_ids = {
            uid
            for uid in (
                tenant.usuario_id, registro.creado_por, registro.actualizado_por, registro.procesado_por,
                registro.anulado_por, registro.eliminado_por,
            )
            if uid is not None
        }
        return NombresNota(
            proveedor_nombre=proveedor[0] if proveedor else None,
            proveedor_identificacion=proveedor[1] if proveedor else None,
            bodegas=bodegas,
            tipo_credito_nombre=credito,
            forma_pago_nombre=forma,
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

    async def datos_tipo_credito(self, tenant: ContextoTenant, tipo_credito_id: int) -> tuple[int, str] | None:
        from app.modules.catalogos.public import obtener_tipo_credito

        tipo = await obtener_tipo_credito(self.session, tenant.empresa_id, tenant.punto_emision_id, tipo_credito_id)
        if tipo is None or not tipo.activo:
            return None
        return tipo.cuotas, tipo.periodicidad

    async def catalogo_items(self, tenant: ContextoTenant, busqueda: str | None, proveedor_id: int | None) -> list[dict]:
        precios: dict[tuple[str, int], Decimal] = {}
        if proveedor_id is not None:
            for fila in (
                await self.session.execute(
                    select(_productos_proveedores.c.producto_id, _productos_proveedores.c.precio_compra).where(
                        _productos_proveedores.c.proveedor_id == proveedor_id
                    )
                )
            ).all():
                precios[("PRODUCTO", fila[0])] = fila[1]
            for fila in (
                await self.session.execute(
                    select(_servicios_proveedores.c.servicio_id, _servicios_proveedores.c.precio_compra).where(
                        _servicios_proveedores.c.proveedor_id == proveedor_id
                    )
                )
            ).all():
                precios[("SERVICIO", fila[0])] = fila[1]

        resultado: list[dict] = []
        for tipo, tabla in (("PRODUCTO", _productos), ("SERVICIO", _servicios)):
            filtros = [tabla.c.empresa_id == tenant.empresa_id, tabla.c.punto_emision_id == tenant.punto_emision_id,
                       tabla.c.activo.is_(True)]
            if busqueda:
                patron = f"%{busqueda}%"
                filtros.append(or_(tabla.c.codigo.ilike(patron), tabla.c.nombre.ilike(patron)))
            columnas = [tabla.c.id, tabla.c.codigo, tabla.c.nombre, cast(tabla.c.tipo_impuesto, String)]
            if tipo == "PRODUCTO":
                columnas.append(tabla.c.aplica_inventario)
            filas = (
                await self.session.execute(select(*columnas).where(*filtros).order_by(tabla.c.nombre).limit(50))
            ).all()
            for fila in filas:
                resultado.append({
                    "tipo": tipo,
                    "id": fila[0],
                    "codigo": fila[1],
                    "nombre": fila[2],
                    "tipo_impuesto": fila[3],
                    "aplica_inventario": bool(fila[4]) if tipo == "PRODUCTO" else False,
                    "precio_compra": precios.get((tipo, fila[0])),
                })
        return resultado

    async def confirmar(self) -> None:
        await self.session.commit()
