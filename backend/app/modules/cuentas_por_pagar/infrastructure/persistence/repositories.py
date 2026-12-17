"""Persistencia de cuentas por pagar con SQLAlchemy. Único lugar del módulo con SQL.

Las cuotas de listado, totales, exportación y detalle salen de una misma consulta base (cuota + documento +
proveedor + cálculos de días, pagado, pendiente, estado visible y cartera). Así los totales cuadran con la suma
de las filas. Las notas de venta en compras (NVC) llegan en la fase 7: su rama no lee ninguna tabla de notas
y no devuelve filas.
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
    false,
    func,
    literal,
    literal_column,
    null,
    or_,
    select,
    union_all,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_pagar.application.dto import ContextoTenant, FiltrosCuentas
from app.modules.cuentas_por_pagar.application.views import (
    CabeceraDocumento,
    CambioFila,
    CuotaEdicion,
    CuotaEditada,
    CuotaFila,
    FilaAuditoria,
    ProveedorResumen,
    RegistroCambio,
    TotalesCuotas,
)
from app.modules.cuentas_por_pagar.domain import reglas
from app.modules.cuentas_por_pagar.infrastructure.persistence.models import (
    CuentaPorPagarCambioModel,
    CuentaPorPagarModel,
    compras_ref,
    empresas_ref,
    notas_venta_compra_ref,
    proveedores_ref,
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
        "tipo_documento",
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
        "proveedor_id",
    }
)
ORDEN_POR_DEFECTO = "fecha_vencimiento"
CERO_NUMERICO = cast(0, Numeric(14, 2))


def _constante(valor: str):
    """Texto fijo del código (nunca entrada del usuario) como literal SQL sin parámetro."""
    return literal_column(f"'{valor}'", String)


def _columna_documento(tabla_cp, tipo_documento: str):
    return tabla_cp.c.compra_id if tipo_documento == reglas.COMPRA else tabla_cp.c.nota_venta_compra_id


def _cuotas_con_documento(empresa_id: int, punto_emision_id: int):
    """Una fila por cuota vigente con su documento. La rama NVC no consulta ninguna tabla de notas (fase 7)."""
    cp = CuentaPorPagarModel.__table__
    tenant = and_(
        cp.c.empresa_id == empresa_id,
        cp.c.punto_emision_id == punto_emision_id,
        cp.c.eliminado_en.is_(None),
    )
    comun = [
        cp.c.id.label("id"),
        cp.c.proveedor_id.label("proveedor_id"),
        cp.c.numero_cuota.label("numero_cuota"),
        cp.c.fecha_emision.label("fecha_emision"),
        cp.c.fecha_vencimiento.label("fecha_vencimiento"),
        cp.c.monto.label("monto"),
        cp.c.retencion.label("retencion"),
        cp.c.saldo.label("saldo"),
        cp.c.estado.label("estado_cuota"),
    ]
    compra = (
        select(
            *comun,
            _constante(reglas.COMPRA).label("tipo_documento"),
            cp.c.compra_id.label("documento_id"),
            compras_ref.c.numero_documento.label("numero_documento"),
            compras_ref.c.total.label("total_documento"),
        )
        .select_from(cp.join(compras_ref, compras_ref.c.id == cp.c.compra_id))
        .where(
            tenant,
            cp.c.compra_id.is_not(None),
            compras_ref.c.empresa_id == empresa_id,
            compras_ref.c.punto_emision_id == punto_emision_id,
            compras_ref.c.eliminado_en.is_(None),
        )
    )
    nota_venta = (
        select(
            *comun,
            _constante(reglas.NOTA_VENTA_COMPRA).label("tipo_documento"),
            cp.c.nota_venta_compra_id.label("documento_id"),
            notas_venta_compra_ref.c.numero_nota.label("numero_documento"),
            notas_venta_compra_ref.c.total.label("total_documento"),
        )
        .select_from(cp.join(notas_venta_compra_ref, notas_venta_compra_ref.c.id == cp.c.nota_venta_compra_id))
        .where(
            tenant,
            cp.c.nota_venta_compra_id.is_not(None),
            notas_venta_compra_ref.c.empresa_id == empresa_id,
            notas_venta_compra_ref.c.punto_emision_id == punto_emision_id,
            notas_venta_compra_ref.c.eliminado_en.is_(None),
        )
    )
    return union_all(compra, nota_venta).subquery("cuotas_documento")


def _base(empresa_id: int, punto_emision_id: int, hoy: date):
    """Consulta base de cuotas con los cálculos de cartera. Todos los listados y totales salen de aquí."""
    docs = _cuotas_con_documento(empresa_id, punto_emision_id)
    dias = case(
        (
            and_(docs.c.saldo > 0, docs.c.fecha_vencimiento < literal(hoy, Date)),
            cast(literal(hoy, Date) - docs.c.fecha_vencimiento, Integer),
        ),
        else_=null(),
    )
    pagado = case(
        (docs.c.estado_cuota == reglas.ESTADO_ANULADA, CERO_NUMERICO),
        else_=docs.c.monto - docs.c.retencion - docs.c.saldo,
    )
    pendiente = case((dias.is_not(None), docs.c.saldo), else_=CERO_NUMERICO)
    estado = case(
        (docs.c.estado_cuota == reglas.ESTADO_ANULADA, _constante(reglas.ESTADO_ANULADA)),
        (docs.c.saldo <= 0, _constante(reglas.ESTADO_PAGADA)),
        (dias.is_not(None), _constante(reglas.ESTADO_VENCIDA)),
        (docs.c.estado_cuota == reglas.ESTADO_PARCIAL, _constante(reglas.ESTADO_PARCIAL)),
        else_=_constante(reglas.ESTADO_PENDIENTE),
    )
    cartera = case(
        (dias.is_(None), _constante(reglas.CARTERA_POR_VENCER)),
        (dias <= 30, _constante(reglas.CARTERA_1_30)),
        (dias <= 60, _constante(reglas.CARTERA_31_60)),
        (dias <= 90, _constante(reglas.CARTERA_61_90)),
        else_=_constante(reglas.CARTERA_MAS_90),
    )
    nombre = func.coalesce(func.nullif(proveedores_ref.c.razon_social, ""), proveedores_ref.c.nombres)
    origen = docs.outerjoin(
        proveedores_ref,
        and_(proveedores_ref.c.id == docs.c.proveedor_id, proveedores_ref.c.empresa_id == empresa_id),
    )
    return (
        select(
            docs.c.id,
            docs.c.proveedor_id,
            docs.c.tipo_documento,
            docs.c.documento_id,
            docs.c.numero_documento,
            docs.c.total_documento,
            docs.c.numero_cuota,
            docs.c.fecha_emision,
            docs.c.fecha_vencimiento,
            docs.c.monto,
            docs.c.retencion,
            docs.c.saldo,
            docs.c.estado_cuota,
            nombre.label("nombre"),
            proveedores_ref.c.identificacion,
            proveedores_ref.c.telefono,
            proveedores_ref.c.correo,
            dias.label("dias"),
            pagado.label("pagado"),
            pendiente.label("pendiente"),
            estado.label("estado"),
            cartera.label("cartera"),
        )
        .select_from(origen)
        .subquery("cuentas_base")
    )


def _lista_blanca(base) -> ListaBlanca:
    c = base.c
    return construir_lista_blanca(
        CampoFiltro("nombre", c.nombre, "text"),
        CampoFiltro("identificacion", c.identificacion, "text"),
        CampoFiltro("numero_documento", c.numero_documento, "text"),
        CampoFiltro("tipo_documento", c.tipo_documento, "enum", ("COM", "NVC")),
        CampoFiltro("estado", c.estado, "enum", reglas.ESTADOS_VISIBLES),
        CampoFiltro("cartera", c.cartera, "enum", reglas.CARTERAS),
        CampoFiltro("numero_cuota", c.numero_cuota, "number"),
        CampoFiltro("fecha_emision", c.fecha_emision, "date"),
        CampoFiltro("fecha_vencimiento", c.fecha_vencimiento, "date"),
        CampoFiltro("dias", c.dias, "number"),
        CampoFiltro("monto", c.monto, "number"),
        CampoFiltro("pagado", c.pagado, "number"),
        CampoFiltro("retencion", c.retencion, "number"),
        CampoFiltro("saldo", c.saldo, "number"),
        CampoFiltro("pendiente", c.pendiente, "number"),
        CampoFiltro("total_documento", c.total_documento, "number"),
        CampoFiltro("proveedor_id", c.proveedor_id, "number"),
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
    if filtros.proveedor_id is not None:
        condiciones.append(c.proveedor_id == filtros.proveedor_id)
    if filtros.tipo_documento is not None:
        condiciones.append(c.tipo_documento == filtros.tipo_documento)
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
        proveedor_id=r["proveedor_id"],
        nombre=r["nombre"] or "",
        identificacion=r["identificacion"] or "",
        telefono=r["telefono"],
        correo=r["correo"],
        tipo_documento=r["tipo_documento"],
        documento_id=r["documento_id"],
        numero_documento=r["numero_documento"],
        total_documento=r["total_documento"],
        numero_cuota=r["numero_cuota"],
        fecha_emision=r["fecha_emision"],
        fecha_vencimiento=r["fecha_vencimiento"],
        dias=r["dias"],
        cartera=r["cartera"],
        monto=r["monto"],
        pagado=r["pagado"],
        retencion=r["retencion"],
        saldo=r["saldo"],
        pendiente=r["pendiente"],
        estado=r["estado"],
        estado_cuota=r["estado_cuota"],
    )


def _filtro_tenant_orm(tenant: ContextoTenant):
    cp = CuentaPorPagarModel
    return and_(
        cp.empresa_id == tenant.empresa_id,
        cp.punto_emision_id == tenant.punto_emision_id,
        cp.eliminado_en.is_(None),
    )


class SqlAlchemyCuentasPorPagarRepositorio:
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
            func.count(),
            func.coalesce(func.sum(c.monto), 0),
            func.coalesce(func.sum(c.pagado), 0),
            func.coalesce(func.sum(c.retencion), 0),
            func.coalesce(func.sum(c.saldo), 0),
            func.coalesce(func.sum(c.pendiente), 0),
        ).select_from(base).where(and_(*_condiciones(base, filtros)))
        conteo, cuota, pagado, retencion, saldo, pendiente = (await self._s.execute(consulta)).one()
        return TotalesCuotas(
            cuota=redondear(cuota),
            pagado=redondear(pagado),
            retencion=redondear(retencion),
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
        if tipo_documento == reglas.NOTA_VENTA_COMPRA:
            return await self._cabecera_nota(tenant, documento_id)
        if tipo_documento != reglas.COMPRA:
            return None
        consulta = (
            select(
                compras_ref.c.numero_documento,
                compras_ref.c.fecha_emision,
                compras_ref.c.fecha_vencimiento,
                compras_ref.c.total,
                compras_ref.c.estado,
                compras_ref.c.proveedor_id,
                tipos_credito_ref.c.nombre.label("tipo_credito"),
                tipos_credito_ref.c.periodicidad,
                proveedores_ref.c.nombres,
                proveedores_ref.c.razon_social,
                proveedores_ref.c.identificacion,
                proveedores_ref.c.telefono,
                proveedores_ref.c.correo,
            )
            .select_from(
                compras_ref.outerjoin(tipos_credito_ref, tipos_credito_ref.c.id == compras_ref.c.tipo_credito_id)
                .outerjoin(
                    proveedores_ref,
                    and_(
                        proveedores_ref.c.id == compras_ref.c.proveedor_id,
                        proveedores_ref.c.empresa_id == tenant.empresa_id,
                    ),
                )
            )
            .where(
                compras_ref.c.id == documento_id,
                compras_ref.c.empresa_id == tenant.empresa_id,
                compras_ref.c.punto_emision_id == tenant.punto_emision_id,
                compras_ref.c.eliminado_en.is_(None),
            )
        )
        fila = (await self._s.execute(consulta)).mappings().first()
        if fila is None:
            return None
        return CabeceraDocumento(
            tipo_documento=tipo_documento,
            documento_id=documento_id,
            numero_documento=fila["numero_documento"],
            fecha_emision=fila["fecha_emision"],
            fecha_vencimiento=fila["fecha_vencimiento"],
            total=fila["total"],
            estado=fila["estado"],
            tipo_credito=fila["tipo_credito"],
            periodicidad=fila["periodicidad"],
            proveedor=ProveedorResumen(
                id=fila["proveedor_id"],
                nombre=(fila["razon_social"] or fila["nombres"] or ""),
                identificacion=fila["identificacion"] or "",
                telefono=fila["telefono"],
                correo=fila["correo"],
            ),
        )

    async def _cabecera_nota(self, tenant: ContextoTenant, documento_id: int) -> CabeceraDocumento | None:
        nota = notas_venta_compra_ref
        consulta = (
            select(
                nota.c.numero_nota,
                nota.c.fecha_emision,
                nota.c.fecha_vencimiento,
                nota.c.total,
                nota.c.estado,
                nota.c.proveedor_id,
                tipos_credito_ref.c.nombre.label("tipo_credito"),
                tipos_credito_ref.c.periodicidad,
                proveedores_ref.c.nombres,
                proveedores_ref.c.razon_social,
                proveedores_ref.c.identificacion,
                proveedores_ref.c.telefono,
                proveedores_ref.c.correo,
            )
            .select_from(
                nota.outerjoin(tipos_credito_ref, tipos_credito_ref.c.id == nota.c.tipo_credito_id)
                .outerjoin(
                    proveedores_ref,
                    and_(
                        proveedores_ref.c.id == nota.c.proveedor_id,
                        proveedores_ref.c.empresa_id == tenant.empresa_id,
                    ),
                )
            )
            .where(
                nota.c.id == documento_id,
                nota.c.empresa_id == tenant.empresa_id,
                nota.c.punto_emision_id == tenant.punto_emision_id,
                nota.c.eliminado_en.is_(None),
            )
        )
        fila = (await self._s.execute(consulta)).mappings().first()
        if fila is None:
            return None
        return CabeceraDocumento(
            tipo_documento=reglas.NOTA_VENTA_COMPRA,
            documento_id=documento_id,
            numero_documento=fila["numero_nota"],
            fecha_emision=fila["fecha_emision"],
            fecha_vencimiento=fila["fecha_vencimiento"],
            total=fila["total"],
            estado=fila["estado"],
            tipo_credito=fila["tipo_credito"],
            periodicidad=fila["periodicidad"],
            proveedor=ProveedorResumen(
                id=fila["proveedor_id"],
                nombre=(fila["razon_social"] or fila["nombres"] or ""),
                identificacion=fila["identificacion"] or "",
                telefono=fila["telefono"],
                correo=fila["correo"],
            ),
        )

    async def cambios(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, pagina: int, tamanio: int
    ) -> Pagina[CambioFila]:
        cam = CuentaPorPagarCambioModel.__table__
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
        cp = CuentaPorPagarModel.__table__
        uc = usuarios_ref.alias("usuario_creado")
        ua = usuarios_ref.alias("usuario_actualizado")
        ue = usuarios_ref.alias("usuario_eliminado")
        origen = (
            cp.outerjoin(compras_ref, compras_ref.c.id == cp.c.compra_id)
            .outerjoin(notas_venta_compra_ref, notas_venta_compra_ref.c.id == cp.c.nota_venta_compra_id)
            .outerjoin(
                proveedores_ref,
                and_(proveedores_ref.c.id == cp.c.proveedor_id, proveedores_ref.c.empresa_id == tenant.empresa_id),
            )
            .outerjoin(uc, uc.c.id == cp.c.creado_por)
            .outerjoin(ua, ua.c.id == cp.c.actualizado_por)
            .outerjoin(ue, ue.c.id == cp.c.eliminado_por)
        )
        condiciones: list[Any] = [
            cp.c.empresa_id == tenant.empresa_id,
            cp.c.punto_emision_id == tenant.punto_emision_id,
        ]
        if busqueda:
            patron = f"%{escapar_like(busqueda)}%"
            condiciones.append(
                or_(
                    func.coalesce(compras_ref.c.numero_documento, notas_venta_compra_ref.c.numero_nota).ilike(
                        patron, escape=CARACTER_ESCAPE_LIKE
                    ),
                    proveedores_ref.c.nombres.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                )
            )
        if documento is not None:
            tipo, documento_id = documento
            condiciones.append(_columna_documento(cp, tipo) == documento_id)
        total = (
            await self._s.execute(select(func.count()).select_from(origen).where(and_(*condiciones)))
        ).scalar_one()
        consulta = (
            select(
                cp.c.id.label("cuota_id"),
                case(
                    (cp.c.compra_id.is_not(None), _constante(reglas.COMPRA)),
                    else_=_constante(reglas.NOTA_VENTA_COMPRA),
                ).label("tipo_documento"),
                func.coalesce(compras_ref.c.numero_documento, notas_venta_compra_ref.c.numero_nota).label(
                    "numero_documento"
                ),
                cp.c.numero_cuota,
                uc.c.nombre_completo.label("creado_por"),
                cp.c.creado_en,
                ua.c.nombre_completo.label("actualizado_por"),
                cp.c.actualizado_en,
                ue.c.nombre_completo.label("eliminado_por"),
                cp.c.eliminado_en,
            )
            .select_from(origen)
            .where(and_(*condiciones))
            .order_by(cp.c.creado_en.desc(), cp.c.id.desc())
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        filas = (await self._s.execute(consulta)).mappings().all()
        elementos = [
            FilaAuditoria(
                cuota_id=f["cuota_id"],
                tipo_documento=f["tipo_documento"],
                numero_documento=f["numero_documento"],
                numero_cuota=f["numero_cuota"],
                creado_por=f["creado_por"],
                creado_en=f["creado_en"],
                actualizado_por=f["actualizado_por"],
                actualizado_en=f["actualizado_en"],
                eliminado_por=f["eliminado_por"],
                eliminado_en=f["eliminado_en"],
            )
            for f in filas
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
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, bloquear: bool = False
    ) -> list[CuentaPorPagarModel]:
        cp = CuentaPorPagarModel
        consulta = (
            select(cp)
            .where(
                _filtro_tenant_orm(tenant),
                _columna_documento_orm(tipo_documento) == documento_id,
            )
            .order_by(cp.numero_cuota, cp.id)
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return list((await self._s.execute(consulta)).scalars().all())

    async def cuotas_por_ids_orm(
        self, tenant: ContextoTenant, ids: Sequence[int], bloquear: bool = False
    ) -> list[CuentaPorPagarModel]:
        if not ids:
            return []
        cp = CuentaPorPagarModel
        consulta = select(cp).where(_filtro_tenant_orm(tenant), cp.id.in_(list(ids))).order_by(cp.id)
        if bloquear:
            consulta = consulta.with_for_update()
        return list((await self._s.execute(consulta)).scalars().all())

    async def numeros_compra(self, tenant: ContextoTenant, compra_ids: Sequence[int]) -> dict[int, str | None]:
        if not compra_ids:
            return {}
        filas = await self._s.execute(
            select(compras_ref.c.id, compras_ref.c.numero_documento).where(
                compras_ref.c.id.in_(list(compra_ids)),
                compras_ref.c.empresa_id == tenant.empresa_id,
            )
        )
        return {fila[0]: fila[1] for fila in filas.all()}

    async def numeros_nota(self, tenant: ContextoTenant, nota_ids: Sequence[int]) -> dict[int, str | None]:
        if not nota_ids:
            return {}
        filas = await self._s.execute(
            select(notas_venta_compra_ref.c.id, notas_venta_compra_ref.c.numero_nota).where(
                notas_venta_compra_ref.c.id.in_(list(nota_ids)),
                notas_venta_compra_ref.c.empresa_id == tenant.empresa_id,
            )
        )
        return {fila[0]: fila[1] for fila in filas.all()}

    async def existe_proveedor(self, tenant: ContextoTenant, proveedor_id: int) -> bool:
        resultado = await self._s.execute(
            select(proveedores_ref.c.id).where(
                proveedores_ref.c.id == proveedor_id,
                proveedores_ref.c.empresa_id == tenant.empresa_id,
            )
        )
        return resultado.scalar_one_or_none() is not None

    async def bloquear_compra(self, tenant: ContextoTenant, compra_id: int) -> bool:
        """Bloquea la compra (FOR UPDATE) para que dos llamadas no creen cuotas duplicadas. False si no es del tenant."""
        resultado = await self._s.execute(
            select(compras_ref.c.id)
            .where(
                compras_ref.c.id == compra_id,
                compras_ref.c.empresa_id == tenant.empresa_id,
                compras_ref.c.punto_emision_id == tenant.punto_emision_id,
                compras_ref.c.eliminado_en.is_(None),
            )
            .with_for_update()
        )
        return resultado.scalar_one_or_none() is not None

    async def insertar(self, filas: list[CuentaPorPagarModel]) -> None:
        self._s.add_all(filas)
        await self._s.flush()

    async def saldos_por_documento(
        self, tenant: ContextoTenant, tipo_documento: str, ids: Sequence[int]
    ) -> dict[int, tuple[Decimal, Decimal]]:
        if not ids:
            return {}
        cp = CuentaPorPagarModel.__table__
        columna = _columna_documento(cp, tipo_documento)
        consulta = (
            select(
                columna.label("documento_id"),
                func.sum(
                    case(
                        (cp.c.estado != reglas.ESTADO_ANULADA, cp.c.monto - cp.c.retencion - cp.c.saldo),
                        else_=CERO_NUMERICO,
                    )
                ).label("pagado"),
                func.sum(case((cp.c.estado != reglas.ESTADO_ANULADA, cp.c.saldo), else_=CERO_NUMERICO)).label("saldo"),
            )
            .where(
                cp.c.empresa_id == tenant.empresa_id,
                cp.c.punto_emision_id == tenant.punto_emision_id,
                cp.c.eliminado_en.is_(None),
                columna.in_(list(ids)),
            )
            .group_by(columna)
        )
        return {fila[0]: (redondear(fila[1]), redondear(fila[2])) for fila in (await self._s.execute(consulta)).all()}

    async def hay_abonos(self, tenant: ContextoTenant, tipo_documento: str, documento_id: int) -> bool:
        cp = CuentaPorPagarModel.__table__
        consulta = select(func.count()).select_from(cp).where(
            cp.c.empresa_id == tenant.empresa_id,
            cp.c.punto_emision_id == tenant.punto_emision_id,
            cp.c.eliminado_en.is_(None),
            _columna_documento(cp, tipo_documento) == documento_id,
            cp.c.estado != reglas.ESTADO_ANULADA,
            cp.c.saldo < cp.c.monto - cp.c.retencion,
        )
        return (await self._s.execute(consulta)).scalar_one() > 0

    async def pendientes_proveedor(self, tenant: ContextoTenant, proveedor_id: int) -> list[Any]:
        cp = CuentaPorPagarModel.__table__
        consulta = (
            select(
                cp.c.id,
                cp.c.proveedor_id,
                cp.c.compra_id,
                cp.c.nota_venta_compra_id,
                func.coalesce(compras_ref.c.numero_documento, notas_venta_compra_ref.c.numero_nota).label(
                    "numero_documento"
                ),
                cp.c.numero_cuota,
                cp.c.fecha_vencimiento,
                cp.c.monto,
                cp.c.retencion,
                cp.c.saldo,
                cp.c.estado,
            )
            .select_from(
                cp.outerjoin(compras_ref, compras_ref.c.id == cp.c.compra_id).outerjoin(
                    notas_venta_compra_ref, notas_venta_compra_ref.c.id == cp.c.nota_venta_compra_id
                )
            )
            .where(
                cp.c.empresa_id == tenant.empresa_id,
                cp.c.punto_emision_id == tenant.punto_emision_id,
                cp.c.eliminado_en.is_(None),
                cp.c.proveedor_id == proveedor_id,
                cp.c.estado != reglas.ESTADO_ANULADA,
                cp.c.saldo > 0,
            )
            .order_by(cp.c.fecha_vencimiento, cp.c.id)
        )
        return list((await self._s.execute(consulta)).mappings().all())

    async def bloquear_cuotas_documento(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int
    ) -> list[CuotaEdicion]:
        cuotas = await self.cuotas_documento_orm(tenant, tipo_documento, documento_id, bloquear=True)
        return [
            CuotaEdicion(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                pagado=reglas.pagado_cuota(c.monto, c.retencion, c.saldo) if c.estado != reglas.ESTADO_ANULADA else CERO,
                retencion=redondear(c.retencion),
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
            cuota.retencion = editada.retencion
            cuota.saldo = editada.saldo
            cuota.estado = editada.estado
            cuota.actualizado_por = usuario_id
            cuota.actualizado_en = ahora
        for cambio in cambios:
            self._s.add(
                CuentaPorPagarCambioModel(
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


def _columna_documento_orm(tipo_documento: str):
    cp = CuentaPorPagarModel
    return cp.compra_id if tipo_documento == reglas.COMPRA else cp.nota_venta_compra_id


class SqlAlchemyUnidadDeTrabajo:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def commit(self) -> None:
        await self._s.commit()
