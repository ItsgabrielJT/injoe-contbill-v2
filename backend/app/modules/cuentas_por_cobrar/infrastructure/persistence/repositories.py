"""Persistencia de cuentas por cobrar con SQLAlchemy. Único lugar del módulo con SQL.

Las cuotas de listado, totales, exportación y detalle salen de una misma consulta base (cuota + factura +
cliente + cálculos de días, pagado, pendiente, estado visible y cartera). Así los totales cuadran con la suma
de las filas. La CxC no tiene retención: la columna $ RETENCIÓN es siempre 0.00.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Date,
    Integer,
    Numeric,
    String,
    and_,
    case,
    cast,
    func,
    literal,
    literal_column,
    or_,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant, FiltrosCuentas
from app.modules.cuentas_por_cobrar.application.views import (
    CabeceraDocumento,
    CambioFila,
    ClienteResumen,
    CuotaEdicion,
    CuotaEditada,
    CuotaFila,
    FilaAuditoria,
    RegistroCambio,
    TotalesCuotas,
)
from app.modules.cuentas_por_cobrar.domain import reglas
from app.modules.cuentas_por_cobrar.infrastructure.persistence.models import (
    CuentaPorCobrarCambioModel,
    CuentaPorCobrarModel,
    clientes_ref,
    empresas_ref,
    facturas_ref,
    tipos_credito_ref,
    usuarios_ref,
)
from app.shared.application.paginacion import Pagina, parsear_orden
from app.shared.domain.dinero import CERO, redondear
from app.shared.infrastructure.filtros.constructor import CARACTER_ESCAPE_LIKE, escapar_like
from app.shared.infrastructure.filtros.dependencias import aplicar_filtros
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, ListaBlanca, construir_lista_blanca

ORDENABLES = frozenset(
    {
        "nombre",
        "identificacion",
        "numero_documento",
        "total_documento",
        "numero_cuota",
        "fecha_emision",
        "fecha_vencimiento",
        "dias",
        "cartera",
        "monto",
        "pagado",
        "saldo",
        "pendiente",
        "estado",
        "cliente_id",
    }
)
ORDEN_POR_DEFECTO = "fecha_vencimiento"
CERO_NUMERICO = cast(0, Numeric(14, 2))
ESTADO_AUTORIZADA_SQL = "AUTORIZADA"


def _constante(valor: str):
    """Texto fijo del código (nunca entrada del usuario) como literal SQL sin parámetro."""
    return literal_column(f"'{valor}'", String)


def _base(empresa_id: int, punto_emision_id: int, hoy: date):
    """Consulta base de cuotas con los cálculos de cartera. Todos los listados y totales salen de aquí."""
    cc = CuentaPorCobrarModel.__table__
    f = facturas_ref
    tenant = and_(
        cc.c.empresa_id == empresa_id,
        cc.c.punto_emision_id == punto_emision_id,
        cc.c.eliminado_en.is_(None),
    )
    dias = case(
        (
            and_(cc.c.saldo > 0, cc.c.fecha_vencimiento < literal(hoy, Date)),
            cast(literal(hoy, Date) - cc.c.fecha_vencimiento, Integer),
        ),
        else_=None,
    )
    pagado = case(
        (cc.c.estado == reglas.ESTADO_ANULADA, CERO_NUMERICO),
        else_=cc.c.monto - cc.c.saldo,
    )
    pendiente = case((dias.is_not(None), cc.c.saldo), else_=CERO_NUMERICO)
    estado = case(
        (cc.c.estado == reglas.ESTADO_ANULADA, _constante(reglas.ESTADO_ANULADA)),
        (cc.c.saldo <= 0, _constante(reglas.ESTADO_PAGADA)),
        (dias.is_not(None), _constante(reglas.ESTADO_VENCIDA)),
        (cc.c.estado == reglas.ESTADO_PARCIAL, _constante(reglas.ESTADO_PARCIAL)),
        else_=_constante(reglas.ESTADO_PENDIENTE),
    )
    cartera = case(
        (dias.is_(None), _constante(reglas.CARTERA_POR_VENCER)),
        (dias <= 30, _constante(reglas.CARTERA_1_30)),
        (dias <= 60, _constante(reglas.CARTERA_31_60)),
        (dias <= 90, _constante(reglas.CARTERA_61_90)),
        else_=_constante(reglas.CARTERA_MAS_90),
    )
    nombre = func.coalesce(func.nullif(clientes_ref.c.razon_social, ""), clientes_ref.c.nombres)
    origen = (
        cc.join(f, and_(f.c.id == cc.c.factura_id, f.c.empresa_id == empresa_id))
        .outerjoin(
            clientes_ref,
            and_(clientes_ref.c.id == cc.c.cliente_id, clientes_ref.c.empresa_id == empresa_id),
        )
    )
    return (
        select(
            cc.c.id.label("id"),
            cc.c.cliente_id.label("cliente_id"),
            _constante(reglas.FACTURA).label("tipo_documento"),
            cc.c.factura_id.label("documento_id"),
            f.c.numero.label("numero_documento"),
            cc.c.numero_recibo.label("numero_recibo"),
            f.c.total.label("total_documento"),
            cc.c.numero_cuota.label("numero_cuota"),
            cc.c.fecha_emision.label("fecha_emision"),
            cc.c.fecha_vencimiento.label("fecha_vencimiento"),
            cc.c.monto.label("monto"),
            cc.c.saldo.label("saldo"),
            cc.c.estado.label("estado_cuota"),
            nombre.label("nombre"),
            clientes_ref.c.identificacion.label("identificacion"),
            clientes_ref.c.telefono_fiscal.label("telefono"),
            clientes_ref.c.correo_fiscal.label("correo"),
            dias.label("dias"),
            pagado.label("pagado"),
            pendiente.label("pendiente"),
            estado.label("estado"),
            cartera.label("cartera"),
        )
        .select_from(origen)
        .where(tenant)
        .subquery("cuentas_base")
    )


def _lista_blanca(base) -> ListaBlanca:
    c = base.c
    return construir_lista_blanca(
        CampoFiltro("nombre", c.nombre, "text"),
        CampoFiltro("identificacion", c.identificacion, "text"),
        CampoFiltro("numero_documento", c.numero_documento, "text"),
        CampoFiltro("tipo_documento", c.tipo_documento, "enum", (reglas.FACTURA,)),
        CampoFiltro("estado", c.estado, "enum", reglas.ESTADOS_VISIBLES),
        CampoFiltro("cartera", c.cartera, "enum", reglas.CARTERAS),
        CampoFiltro("numero_cuota", c.numero_cuota, "number"),
        CampoFiltro("fecha_emision", c.fecha_emision, "date"),
        CampoFiltro("fecha_vencimiento", c.fecha_vencimiento, "date"),
        CampoFiltro("dias", c.dias, "number"),
        CampoFiltro("monto", c.monto, "number"),
        CampoFiltro("pagado", c.pagado, "number"),
        CampoFiltro("saldo", c.saldo, "number"),
        CampoFiltro("pendiente", c.pendiente, "number"),
        CampoFiltro("total_documento", c.total_documento, "number"),
        CampoFiltro("cliente_id", c.cliente_id, "number"),
    )


def _condiciones(base, filtros: FiltrosCuentas) -> list[Any]:
    c = base.c
    condiciones: list[Any] = []
    if filtros.busqueda:
        patron = f"%{escapar_like(filtros.busqueda)}%"
        condiciones.append(
            or_(
                c.nombre.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                c.identificacion.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                c.numero_documento.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
            )
        )
    if filtros.cliente_id is not None:
        condiciones.append(c.cliente_id == filtros.cliente_id)
    if filtros.cartera is not None:
        condiciones.append(c.cartera == filtros.cartera)
    if filtros.estado is not None:
        condiciones.append(c.estado == filtros.estado)
    else:
        condiciones.append(c.estado != reglas.ESTADO_ANULADA)
    if filtros.emision_desde is not None:
        condiciones.append(c.fecha_emision >= filtros.emision_desde)
    if filtros.emision_hasta is not None:
        condiciones.append(c.fecha_emision <= filtros.emision_hasta)
    if filtros.vence_desde is not None:
        condiciones.append(c.fecha_vencimiento >= filtros.vence_desde)
    if filtros.vence_hasta is not None:
        condiciones.append(c.fecha_vencimiento <= filtros.vence_hasta)
    if filtros.solo_vencidas:
        condiciones.append(c.dias.is_not(None))
    if filtros.condiciones:
        condiciones.extend(aplicar_filtros(filtros.condiciones, _lista_blanca(base)))
    return condiciones


def _orden(base, orden: str | None) -> tuple[Any, ...]:
    c = base.c
    if not orden:
        return (c.dias.desc().nulls_last(), c.fecha_vencimiento.asc(), c.id.asc())
    parseado = parsear_orden(orden, ORDENABLES, ORDEN_POR_DEFECTO)
    columna = c[parseado.campo]
    direccion = columna.desc() if parseado.descendente else columna.asc()
    return (direccion.nulls_last(), c.id.asc())


def _fila(r: Any) -> CuotaFila:
    return CuotaFila(
        id=r["id"],
        cliente_id=r["cliente_id"],
        nombre=r["nombre"] or "",
        identificacion=r["identificacion"] or "",
        telefono=r["telefono"],
        correo=r["correo"],
        tipo_documento=r["tipo_documento"],
        documento_id=r["documento_id"],
        numero_documento=r["numero_documento"],
        numero_recibo=r["numero_recibo"],
        total_documento=r["total_documento"],
        numero_cuota=r["numero_cuota"],
        fecha_emision=r["fecha_emision"],
        fecha_vencimiento=r["fecha_vencimiento"],
        dias=r["dias"],
        cartera=r["cartera"],
        monto=r["monto"],
        pagado=r["pagado"],
        saldo=r["saldo"],
        pendiente=r["pendiente"],
        estado=r["estado"],
        estado_cuota=r["estado_cuota"],
    )


def _filtro_tenant_orm(tenant: ContextoTenant):
    cc = CuentaPorCobrarModel
    return and_(
        cc.empresa_id == tenant.empresa_id,
        cc.punto_emision_id == tenant.punto_emision_id,
        cc.eliminado_en.is_(None),
    )


class SqlAlchemyCuentasPorCobrarRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    # ---------- listados y totales (consulta base) ----------

    async def listar(
        self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date, pagina: int, tamanio: int
    ) -> Pagina[CuotaFila]:
        base = _base(tenant.empresa_id, tenant.punto_emision_id, hoy)
        condiciones = _condiciones(base, filtros)
        total = (await self._s.execute(select(func.count()).select_from(base).where(and_(*condiciones)))).scalar_one()
        consulta = (
            select(*base.c)
            .where(and_(*condiciones))
            .order_by(*_orden(base, filtros.orden))
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        filas = (await self._s.execute(consulta)).mappings().all()
        return Pagina(elementos=[_fila(f) for f in filas], total=total, pagina=pagina, tamanio=tamanio)

    async def listar_todas(
        self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date, limite: int
    ) -> tuple[int, list[CuotaFila]]:
        base = _base(tenant.empresa_id, tenant.punto_emision_id, hoy)
        condiciones = _condiciones(base, filtros)
        total = (await self._s.execute(select(func.count()).select_from(base).where(and_(*condiciones)))).scalar_one()
        consulta = select(*base.c).where(and_(*condiciones)).order_by(*_orden(base, filtros.orden)).limit(limite)
        filas = (await self._s.execute(consulta)).mappings().all()
        return total, [_fila(f) for f in filas]

    async def totales(self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date) -> TotalesCuotas:
        """Totales de TODO lo filtrado (no solo de la página)."""
        base = _base(tenant.empresa_id, tenant.punto_emision_id, hoy)
        c = base.c
        consulta = select(
            func.coalesce(func.sum(c.monto), 0),
            func.coalesce(func.sum(c.pagado), 0),
            func.coalesce(func.sum(c.saldo), 0),
            func.coalesce(func.sum(c.pendiente), 0),
        ).select_from(base).where(and_(*_condiciones(base, filtros)))
        cuota, pagado, saldo, pendiente = (await self._s.execute(consulta)).one()
        return TotalesCuotas(
            cuota=redondear(cuota),
            pagado=redondear(pagado),
            retencion=redondear(0),
            saldo=redondear(saldo),
            pendiente=redondear(pendiente),
        )

    async def cuotas_documento(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, hoy: date
    ) -> list[CuotaFila]:
        base = _base(tenant.empresa_id, tenant.punto_emision_id, hoy)
        c = base.c
        consulta = (
            select(*c)
            .where(c.tipo_documento == tipo_documento, c.documento_id == documento_id)
            .order_by(c.numero_cuota, c.id)
        )
        return [_fila(f) for f in (await self._s.execute(consulta)).mappings().all()]

    # ---------- documento, historial y auditoría ----------

    async def cabecera(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int
    ) -> CabeceraDocumento | None:
        if tipo_documento != reglas.FACTURA:
            return None
        f = facturas_ref
        consulta = (
            select(
                f.c.numero,
                f.c.fecha_emision,
                f.c.fecha_vencimiento,
                f.c.total,
                f.c.estado,
                f.c.cliente_id,
                tipos_credito_ref.c.nombre.label("tipo_credito"),
                tipos_credito_ref.c.periodicidad,
                clientes_ref.c.nombres,
                clientes_ref.c.razon_social,
                clientes_ref.c.identificacion,
                clientes_ref.c.telefono_fiscal,
                clientes_ref.c.correo_fiscal,
            )
            .select_from(
                f.outerjoin(tipos_credito_ref, tipos_credito_ref.c.id == f.c.tipo_credito_id).outerjoin(
                    clientes_ref,
                    and_(clientes_ref.c.id == f.c.cliente_id, clientes_ref.c.empresa_id == tenant.empresa_id),
                )
            )
            .where(
                f.c.id == documento_id,
                f.c.empresa_id == tenant.empresa_id,
                f.c.punto_emision_id == tenant.punto_emision_id,
            )
        )
        fila = (await self._s.execute(consulta)).mappings().first()
        if fila is None or fila["cliente_id"] is None:
            return None  # consumidor final: no tiene cuentas por cobrar
        return CabeceraDocumento(
            tipo_documento=tipo_documento,
            documento_id=documento_id,
            numero_documento=fila["numero"],
            fecha_emision=fila["fecha_emision"],
            fecha_vencimiento=fila["fecha_vencimiento"],
            total=fila["total"],
            estado=fila["estado"],
            tipo_credito=fila["tipo_credito"],
            periodicidad=fila["periodicidad"],
            cliente=ClienteResumen(
                id=fila["cliente_id"],
                nombre=(fila["razon_social"] or fila["nombres"] or ""),
                identificacion=fila["identificacion"] or "",
                telefono=fila["telefono_fiscal"],
                correo=fila["correo_fiscal"],
            ),
        )

    async def cambios(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, pagina: int, tamanio: int
    ) -> Pagina[CambioFila]:
        cam = CuentaPorCobrarCambioModel.__table__
        condiciones = and_(
            cam.c.empresa_id == tenant.empresa_id,
            cam.c.punto_emision_id == tenant.punto_emision_id,
            cam.c.tipo_documento == tipo_documento,
            cam.c.documento_id == documento_id,
        )
        total = (await self._s.execute(select(func.count()).select_from(cam).where(condiciones))).scalar_one()
        consulta = (
            select(
                cam.c.id,
                cam.c.numero_cuota,
                cam.c.campo,
                cam.c.valor_anterior,
                cam.c.valor_nuevo,
                cam.c.cambiado_en,
                usuarios_ref.c.nombre_completo.label("cambiado_por"),
            )
            .select_from(cam.outerjoin(usuarios_ref, usuarios_ref.c.id == cam.c.cambiado_por))
            .where(condiciones)
            .order_by(cam.c.cambiado_en.desc(), cam.c.id.desc())
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        filas = (await self._s.execute(consulta)).mappings().all()
        elementos = [
            CambioFila(
                id=f["id"],
                numero_cuota=f["numero_cuota"],
                campo=f["campo"],
                valor_anterior=f["valor_anterior"],
                valor_nuevo=f["valor_nuevo"],
                cambiado_por=f["cambiado_por"],
                cambiado_en=f["cambiado_en"],
            )
            for f in filas
        ]
        return Pagina(elementos=elementos, total=total, pagina=pagina, tamanio=tamanio)

    async def auditoria(
        self,
        tenant: ContextoTenant,
        pagina: int,
        tamanio: int,
        busqueda: str | None,
        documento: tuple[str, int] | None = None,
    ) -> Pagina[FilaAuditoria]:
        cc = CuentaPorCobrarModel.__table__
        f = facturas_ref
        uc = usuarios_ref.alias("usuario_creado")
        ua = usuarios_ref.alias("usuario_actualizado")
        ue = usuarios_ref.alias("usuario_eliminado")
        origen = (
            cc.outerjoin(f, f.c.id == cc.c.factura_id)
            .outerjoin(
                clientes_ref,
                and_(clientes_ref.c.id == cc.c.cliente_id, clientes_ref.c.empresa_id == tenant.empresa_id),
            )
            .outerjoin(uc, uc.c.id == cc.c.creado_por)
            .outerjoin(ua, ua.c.id == cc.c.actualizado_por)
            .outerjoin(ue, ue.c.id == cc.c.eliminado_por)
        )
        condiciones: list[Any] = [
            cc.c.empresa_id == tenant.empresa_id,
            cc.c.punto_emision_id == tenant.punto_emision_id,
        ]
        if busqueda:
            patron = f"%{escapar_like(busqueda)}%"
            condiciones.append(
                or_(
                    f.c.numero.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                    clientes_ref.c.nombres.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                )
            )
        if documento is not None:
            _, documento_id = documento
            condiciones.append(cc.c.factura_id == documento_id)
        total = (
            await self._s.execute(select(func.count()).select_from(origen).where(and_(*condiciones)))
        ).scalar_one()
        consulta = (
            select(
                cc.c.id.label("cuota_id"),
                _constante(reglas.FACTURA).label("tipo_documento"),
                f.c.numero.label("numero_documento"),
                cc.c.numero_cuota,
                uc.c.nombre_completo.label("creado_por"),
                cc.c.creado_en,
                ua.c.nombre_completo.label("actualizado_por"),
                cc.c.actualizado_en,
                ue.c.nombre_completo.label("eliminado_por"),
                cc.c.eliminado_en,
            )
            .select_from(origen)
            .where(and_(*condiciones))
            .order_by(cc.c.creado_en.desc(), cc.c.id.desc())
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        filas = (await self._s.execute(consulta)).mappings().all()
        elementos = [
            FilaAuditoria(
                cuota_id=f_["cuota_id"],
                tipo_documento=f_["tipo_documento"],
                numero_documento=f_["numero_documento"],
                numero_cuota=f_["numero_cuota"],
                creado_por=f_["creado_por"],
                creado_en=f_["creado_en"],
                actualizado_por=f_["actualizado_por"],
                actualizado_en=f_["actualizado_en"],
                eliminado_por=f_["eliminado_por"],
                eliminado_en=f_["eliminado_en"],
            )
            for f_ in filas
        ]
        return Pagina(elementos=elementos, total=total, pagina=pagina, tamanio=tamanio)

    async def encabezado_empresa(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None]:
        fila = (
            await self._s.execute(
                select(empresas_ref.c.nombre, empresas_ref.c.ruc, empresas_ref.c.ruta_logo).where(
                    empresas_ref.c.id == tenant.empresa_id
                )
            )
        ).one_or_none()
        if fila is None:
            return "", None, None
        return fila[0], fila[1], fila[2]

    async def nombre_usuario(self, usuario_id: int) -> str | None:
        return (
            await self._s.execute(select(usuarios_ref.c.nombre_completo).where(usuarios_ref.c.id == usuario_id))
        ).scalar_one_or_none()

    # ---------- escritura (ORM, con bloqueo cuando se modifica) ----------

    async def cuotas_documento_orm(
        self, tenant: ContextoTenant, documento_id: int, bloquear: bool = False
    ) -> list[CuentaPorCobrarModel]:
        cc = CuentaPorCobrarModel
        consulta = (
            select(cc)
            .where(_filtro_tenant_orm(tenant), cc.factura_id == documento_id)
            .order_by(cc.numero_cuota, cc.id)
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return list((await self._s.execute(consulta)).scalars().all())

    async def cuotas_por_ids_orm(
        self, tenant: ContextoTenant, ids: Sequence[int], bloquear: bool = False
    ) -> list[CuentaPorCobrarModel]:
        if not ids:
            return []
        cc = CuentaPorCobrarModel
        consulta = select(cc).where(_filtro_tenant_orm(tenant), cc.id.in_(list(ids))).order_by(cc.id)
        if bloquear:
            consulta = consulta.with_for_update()
        return list((await self._s.execute(consulta)).scalars().all())

    async def bloquear_factura(self, tenant: ContextoTenant, factura_id: int) -> tuple[int, str] | None:
        """Bloquea la factura (FOR UPDATE) para que dos llamadas no creen cuotas duplicadas.
        Devuelve (cliente_id, numero) o None si no es del tenant o es de consumidor final."""
        f = facturas_ref
        fila = (
            await self._s.execute(
                select(f.c.cliente_id, f.c.numero)
                .where(
                    f.c.id == factura_id,
                    f.c.empresa_id == tenant.empresa_id,
                    f.c.punto_emision_id == tenant.punto_emision_id,
                )
                .with_for_update()
            )
        ).one_or_none()
        if fila is None or fila[0] is None:
            return None
        return fila[0], fila[1]

    async def marcar_cuentas_generadas(self, tenant: ContextoTenant, factura_id: int, ahora: datetime) -> None:
        """Sella cuentas_cobrar_generadas_en de la factura y limpia el error de CxC (si lo había)."""
        f = facturas_ref
        await self._s.execute(
            update(f)
            .where(f.c.id == factura_id, f.c.empresa_id == tenant.empresa_id)
            .values(cuentas_cobrar_generadas_en=ahora, error_cuentas_cobrar=None)
        )
        await self._s.flush()

    async def existe_cliente(self, tenant: ContextoTenant, cliente_id: int) -> bool:
        resultado = await self._s.execute(
            select(clientes_ref.c.id).where(
                clientes_ref.c.id == cliente_id,
                clientes_ref.c.empresa_id == tenant.empresa_id,
            )
        )
        return resultado.scalar_one_or_none() is not None

    async def insertar(self, filas: list[CuentaPorCobrarModel]) -> None:
        self._s.add_all(filas)
        await self._s.flush()

    async def saldos_por_documento(
        self, tenant: ContextoTenant, ids: Sequence[int]
    ) -> dict[int, tuple[Decimal, Decimal]]:
        if not ids:
            return {}
        cc = CuentaPorCobrarModel.__table__
        consulta = (
            select(
                cc.c.factura_id.label("documento_id"),
                func.sum(case((cc.c.estado != reglas.ESTADO_ANULADA, cc.c.monto - cc.c.saldo), else_=CERO_NUMERICO)).label(
                    "pagado"
                ),
                func.sum(case((cc.c.estado != reglas.ESTADO_ANULADA, cc.c.saldo), else_=CERO_NUMERICO)).label("saldo"),
            )
            .where(
                cc.c.empresa_id == tenant.empresa_id,
                cc.c.punto_emision_id == tenant.punto_emision_id,
                cc.c.eliminado_en.is_(None),
                cc.c.factura_id.in_(list(ids)),
            )
            .group_by(cc.c.factura_id)
        )
        return {fila[0]: (redondear(fila[1]), redondear(fila[2])) for fila in (await self._s.execute(consulta)).all()}

    async def facturas_sin_cuentas(
        self, tenant: ContextoTenant, cliente_id: int | None, bloquear: bool = False
    ) -> list[Any]:
        """Facturas AUTORIZADAS con cliente (no consumidor final), con total > 0 y sin cuotas vigentes."""
        f = facturas_ref
        cc = CuentaPorCobrarModel.__table__
        con_cuentas = (
            select(cc.c.id)
            .where(cc.c.factura_id == f.c.id, cc.c.eliminado_en.is_(None))
            .exists()
        )
        consulta = (
            select(f.c.id, f.c.cliente_id, f.c.numero, f.c.fecha_emision, f.c.fecha_pago, f.c.total)
            .where(
                f.c.empresa_id == tenant.empresa_id,
                f.c.punto_emision_id == tenant.punto_emision_id,
                cast(f.c.estado, String) == ESTADO_AUTORIZADA_SQL,
                f.c.cliente_id.is_not(None),
                f.c.total > 0,
                ~con_cuentas,
            )
            .order_by(f.c.id)
        )
        if cliente_id is not None:
            consulta = consulta.where(f.c.cliente_id == cliente_id)
        if bloquear:
            consulta = consulta.with_for_update(of=f)
        return list((await self._s.execute(consulta)).mappings().all())

    async def bloquear_cuotas_documento(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int
    ) -> list[CuotaEdicion]:
        cuotas = await self.cuotas_documento_orm(tenant, documento_id, bloquear=True)
        return [
            CuotaEdicion(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                pagado=reglas.pagado_cuota(c.monto, c.saldo) if c.estado != reglas.ESTADO_ANULADA else CERO,
                estado=c.estado,
            )
            for c in cuotas
        ]

    async def aplicar_cronograma(
        self,
        tenant: ContextoTenant,
        tipo_documento: str,
        documento_id: int,
        editadas: Sequence[CuotaEditada],
        cambios: Sequence[RegistroCambio],
        usuario_id: int,
        ahora: datetime,
    ) -> None:
        objetos = {c.id: c for c in await self.cuotas_por_ids_orm(tenant, [e.id for e in editadas])}
        for editada in editadas:
            cuota = objetos[editada.id]
            cuota.fecha_vencimiento = editada.fecha_vencimiento
            cuota.monto = editada.monto
            cuota.saldo = editada.saldo
            cuota.estado = editada.estado
            cuota.actualizado_por = usuario_id
            cuota.actualizado_en = ahora
        for cambio in cambios:
            self._s.add(
                CuentaPorCobrarCambioModel(
                    empresa_id=tenant.empresa_id,
                    punto_emision_id=tenant.punto_emision_id,
                    cuenta_id=cambio.cuota_id,
                    tipo_documento=tipo_documento,
                    documento_id=documento_id,
                    numero_cuota=cambio.numero_cuota,
                    campo=cambio.campo,
                    valor_anterior=cambio.valor_anterior,
                    valor_nuevo=cambio.valor_nuevo,
                    cambiado_por=usuario_id,
                    cambiado_en=ahora,
                )
            )
        await self._s.flush()


    async def numeros_factura(self, tenant: ContextoTenant, factura_ids: Sequence[int]) -> dict[int, str | None]:
        if not factura_ids:
            return {}
        f = facturas_ref
        filas = await self._s.execute(
            select(f.c.id, f.c.numero).where(
                f.c.id.in_(list(factura_ids)),
                f.c.empresa_id == tenant.empresa_id,
            )
        )
        return {fila[0]: fila[1] for fila in filas.all()}

    async def pendientes_cliente(self, tenant: ContextoTenant, cliente_id: int) -> list[Any]:
        """Cuotas con saldo de un cliente (sin anuladas), por vencimiento."""
        cc = CuentaPorCobrarModel.__table__
        f = facturas_ref
        consulta = (
            select(
                cc.c.id,
                cc.c.cliente_id,
                cc.c.factura_id,
                f.c.numero.label("numero_documento"),
                cc.c.numero_cuota,
                cc.c.fecha_vencimiento,
                cc.c.monto,
                cc.c.saldo,
                cc.c.estado,
            )
            .select_from(
                cc.outerjoin(f, and_(f.c.id == cc.c.factura_id, f.c.empresa_id == tenant.empresa_id))
            )
            .where(
                cc.c.empresa_id == tenant.empresa_id,
                cc.c.punto_emision_id == tenant.punto_emision_id,
                cc.c.eliminado_en.is_(None),
                cc.c.cliente_id == cliente_id,
                cc.c.estado != reglas.ESTADO_ANULADA,
                cc.c.saldo > 0,
            )
            .order_by(cc.c.fecha_vencimiento, cc.c.id)
        )
        return list((await self._s.execute(consulta)).mappings().all())

class SqlAlchemyUnidadDeTrabajo:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def commit(self) -> None:
        await self._s.commit()
