"""Persistencia de cobros a clientes con SQLAlchemy. Único lugar del módulo con SQL.

Los listados, totales y exportación salen de la misma consulta base con los mismos filtros, así los totales
cuadran con la suma de las filas. Las cuotas CxC se leen solo por cuentas_por_cobrar.public.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import String, and_, cast, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cobros.application.dto import ContextoTenant, FiltrosCobros
from app.modules.cobros.application.ports.repositorios import CobroRegistro
from app.modules.cobros.application.views import FilaAuditoriaCobro, FormaCobrado, TotalesCobros
from app.modules.cobros.domain import exceptions as errores
from app.modules.cobros.domain import reglas
from app.modules.cobros.infrastructure.persistence.models import (
    CobroCuotaModel,
    CobroFormaModel,
    CobroModel,
    bancos_ref,
    clientes_ref,
    cuentas_bancarias_ref,
    empresas_ref,
    formas_pago_ref,
    puntos_emision_ref,
    usuarios_ref,
)
from app.shared.application.paginacion import Pagina, parsear_orden
from app.shared.domain.dinero import CERO
from app.shared.infrastructure.filtros.constructor import CARACTER_ESCAPE_LIKE, escapar_like
from app.shared.infrastructure.filtros.dependencias import aplicar_filtros
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

P = CobroModel.__table__
PC = CobroCuotaModel.__table__
PF = CobroFormaModel.__table__
CL = clientes_ref
FP = formas_pago_ref
CB = cuentas_bancarias_ref
BC = bancos_ref
UC = usuarios_ref.alias("u_creo")
UP = usuarios_ref.alias("u_proceso")
UA = usuarios_ref.alias("u_anulo")
UM = usuarios_ref.alias("u_modifico")
UE = usuarios_ref.alias("u_elimino")

ESTADOS_LISTA = (reglas.ESTADO_PROCESADO, reglas.ESTADO_ANULADO)


def _nombre_cliente():  # noqa: ANN202
    return func.coalesce(func.nullif(CL.c.razon_social, ""), CL.c.nombres)


def _sub_formas_nombre():  # noqa: ANN202
    return (
        select(func.string_agg(FP.c.nombre, " | "))
        .select_from(PF.join(FP, FP.c.id == PF.c.forma_pago_id))
        .where(PF.c.cobro_id == P.c.id)
        .correlate(P)
        .scalar_subquery()
    )


def _sub_cuentas_numero():  # noqa: ANN202
    return (
        select(func.string_agg(CB.c.numero_cuenta, " | "))
        .select_from(PF.join(CB, CB.c.id == PF.c.cuenta_bancaria_id))
        .where(PF.c.cobro_id == P.c.id)
        .correlate(P)
        .scalar_subquery()
    )


def _sub_documentos_formas():  # noqa: ANN202
    return (
        select(func.string_agg(PF.c.numero_documento, " | "))
        .where(PF.c.cobro_id == P.c.id)
        .correlate(P)
        .scalar_subquery()
    )


def _lista_blanca():  # noqa: ANN202
    return construir_lista_blanca(
        CampoFiltro("numero", P.c.numero, "number"),
        CampoFiltro("cliente_nombre", _nombre_cliente(), "text"),
        CampoFiltro("identificacion", CL.c.identificacion, "text"),
        CampoFiltro("fecha", P.c.fecha, "date"),
        CampoFiltro("total", P.c.total, "number"),
        CampoFiltro("estado", P.c.estado, "enum", ESTADOS_LISTA),
        CampoFiltro("forma_pago", _sub_formas_nombre(), "text"),
        CampoFiltro("cuenta_bancaria", _sub_cuentas_numero(), "text"),
        CampoFiltro("numero_documento", _sub_documentos_formas(), "text"),
    )


def _filtro_tenant(tenant: ContextoTenant):  # noqa: ANN202
    return and_(
        P.c.empresa_id == tenant.empresa_id,
        P.c.punto_emision_id == tenant.punto_emision_id,
        P.c.eliminado_en.is_(None),
    )


def _condiciones(tenant: ContextoTenant, f: FiltrosCobros) -> list:
    condiciones = [_filtro_tenant(tenant)]
    if f.estado:
        condiciones.append(P.c.estado == f.estado)
    if f.cliente_id is not None:
        condiciones.append(P.c.cliente_id == f.cliente_id)
    if f.fecha_desde is not None:
        condiciones.append(P.c.fecha >= f.fecha_desde)
    if f.fecha_hasta is not None:
        condiciones.append(P.c.fecha <= f.fecha_hasta)
    if f.forma_pago_id is not None:
        condiciones.append(
            exists(select(PF.c.id).where(PF.c.cobro_id == P.c.id, PF.c.forma_pago_id == f.forma_pago_id))
        )
    if f.cuenta_bancaria_id is not None:
        condiciones.append(
            exists(select(PF.c.id).where(PF.c.cobro_id == P.c.id, PF.c.cuenta_bancaria_id == f.cuenta_bancaria_id))
        )
    if f.busqueda:
        patron = f"%{escapar_like(f.busqueda.upper())}%"
        condiciones.append(
            or_(
                cast(P.c.numero, String).like(patron, escape=CARACTER_ESCAPE_LIKE),
                func.upper(_nombre_cliente()).like(patron, escape=CARACTER_ESCAPE_LIKE),
                CL.c.identificacion.like(patron, escape=CARACTER_ESCAPE_LIKE),
            )
        )
    if f.condiciones:
        condiciones.extend(aplicar_filtros(f.condiciones, _lista_blanca()))
    return condiciones


CAMPOS_ORDEN = {
    "numero": P.c.numero,
    "fecha": P.c.fecha,
    "total": P.c.total,
    "estado": P.c.estado,
    "cliente": _nombre_cliente(),
}


def _orden(valor: str):  # noqa: ANN202
    orden = parsear_orden(valor, set(CAMPOS_ORDEN), "fecha")
    columna = CAMPOS_ORDEN[orden.campo]
    return [columna.desc() if orden.descendente else columna.asc(), P.c.id.desc()]


def _join_listado():  # noqa: ANN202
    return (
        P.join(CL, CL.c.id == P.c.cliente_id)
        .outerjoin(UC, UC.c.id == P.c.creado_por)
        .outerjoin(UP, UP.c.id == P.c.procesado_por)
    )


def _fila_base(r) -> dict:  # noqa: ANN001
    return dict(r)


def _totales(monto) -> TotalesCobros:  # noqa: ANN001
    """El cobrado es el total de las formas, que siempre suma el total del cobro; la retención no aplica en CxC."""
    total = Decimal(monto or 0)
    return TotalesCobros(total=total, pagado=total, retencion=CERO)


class SqlAlchemyCobrosRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    # ---------- validaciones de referencia ----------

    async def cliente_existe(self, tenant: ContextoTenant, cliente_id: int) -> bool:
        consulta = select(CL.c.id).where(
            CL.c.id == cliente_id,
            CL.c.empresa_id == tenant.empresa_id,
            CL.c.punto_emision_id == tenant.punto_emision_id,
        )
        return (await self._s.execute(consulta)).first() is not None

    async def formas_validas(self, tenant: ContextoTenant, ids: list[int]) -> dict[int, str]:
        consulta = select(FP.c.id, FP.c.codigo).where(
            FP.c.id.in_(ids),
            FP.c.empresa_id == tenant.empresa_id,
            FP.c.punto_emision_id == tenant.punto_emision_id,
            FP.c.activo.is_(True),
            FP.c.aplica_venta.is_(True),
            FP.c.eliminado_en.is_(None),
        )
        return {fila[0]: fila[1] for fila in (await self._s.execute(consulta)).all()}

    async def cuentas_validas(self, tenant: ContextoTenant, ids: list[int]) -> set[int]:
        consulta = select(CB.c.id).where(
            CB.c.id.in_(ids),
            CB.c.empresa_id == tenant.empresa_id,
            CB.c.punto_emision_id == tenant.punto_emision_id,
            CB.c.activo.is_(True),
            CB.c.eliminado_en.is_(None),
        )
        return {fila[0] for fila in (await self._s.execute(consulta)).all()}

    async def documentos_ocupados(self, tenant: ContextoTenant, documentos: list[str]) -> set[str]:
        consulta = select(PF.c.numero_documento).where(
            PF.c.empresa_id == tenant.empresa_id,
            PF.c.numero_documento.in_(documentos),
            PF.c.vigente.is_(True),
        )
        return {fila[0] for fila in (await self._s.execute(consulta)).all()}

    # ---------- escritura ----------

    async def bloquear_cobro(self, tenant: ContextoTenant, cobro_id: int) -> CobroRegistro | None:
        consulta = select(CobroModel).where(CobroModel.id == cobro_id, _filtro_tenant(tenant)).with_for_update()
        cobro = (await self._s.execute(consulta)).scalar_one_or_none()
        if cobro is None:
            return None
        return CobroRegistro(id=cobro.id, numero=cobro.numero, estado=cobro.estado)

    async def siguiente_numero(self, tenant: ContextoTenant) -> int:
        # Bloquea la fila del punto de emisión para que dos cobros no tomen el mismo número.
        await self._s.execute(
            select(puntos_emision_ref.c.id)
            .where(puntos_emision_ref.c.id == tenant.punto_emision_id, puntos_emision_ref.c.empresa_id == tenant.empresa_id)
            .with_for_update()
        )
        maximo = (
            await self._s.execute(
                select(func.coalesce(func.max(P.c.numero), 0)).where(
                    P.c.empresa_id == tenant.empresa_id, P.c.punto_emision_id == tenant.punto_emision_id
                )
            )
        ).scalar_one()
        return int(maximo) + 1

    async def insertar_cobro(
        self,
        tenant: ContextoTenant,
        *,
        numero: int,
        cliente_id: int,
        fecha: date,
        descripcion: str | None,
        total: Decimal,
        ahora: datetime,
    ) -> int:
        cobro = CobroModel(
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            numero=numero,
            cliente_id=cliente_id,
            fecha=fecha,
            descripcion=descripcion,
            total=total,
            estado=reglas.ESTADO_PROCESADO,
            procesado_en=ahora,
            procesado_por=tenant.usuario_id,
            creado_por=tenant.usuario_id,
            creado_en=ahora,
        )
        self._s.add(cobro)
        await self._s.flush()
        return cobro.id

    async def insertar_cuotas(self, tenant: ContextoTenant, cobro_id: int, pares: list[tuple[int, Decimal]]) -> None:
        self._s.add_all(
            [
                CobroCuotaModel(
                    empresa_id=tenant.empresa_id,
                    punto_emision_id=tenant.punto_emision_id,
                    cobro_id=cobro_id,
                    cuenta_por_cobrar_id=cuota_id,
                    monto=monto,
                )
                for cuota_id, monto in pares
            ]
        )
        await self._s.flush()

    async def insertar_formas(
        self, tenant: ContextoTenant, cobro_id: int, filas: list[tuple[int, int | None, str, Decimal]], ahora: datetime
    ) -> None:
        self._s.add_all(
            [
                CobroFormaModel(
                    empresa_id=tenant.empresa_id,
                    punto_emision_id=tenant.punto_emision_id,
                    cobro_id=cobro_id,
                    forma_pago_id=forma_id,
                    cuenta_bancaria_id=cuenta,
                    numero_documento=documento,
                    monto=monto,
                    vigente=True,
                    creado_en=ahora,
                )
                for forma_id, cuenta, documento, monto in filas
            ]
        )
        try:
            await self._s.flush()
        except IntegrityError as exc:
            # Pre-validado en el caso de uso; aquí solo cubre una carrera entre dos cobros con el mismo documento.
            raise errores.CobroGuardadoConflicto() from exc

    async def cuotas_del_cobro(self, tenant: ContextoTenant, cobro_id: int) -> list[tuple[int, Decimal]]:
        consulta = (
            select(PC.c.cuenta_por_cobrar_id, PC.c.monto)
            .where(PC.c.cobro_id == cobro_id, PC.c.empresa_id == tenant.empresa_id)
            .order_by(PC.c.id)
        )
        return [(fila[0], fila[1]) for fila in (await self._s.execute(consulta)).all()]

    async def marcar_anulado(self, tenant: ContextoTenant, cobro_id: int, motivo: str, ahora: datetime) -> None:
        await self._s.execute(
            update(CobroModel)
            .where(CobroModel.id == cobro_id, CobroModel.empresa_id == tenant.empresa_id)
            .values(
                estado=reglas.ESTADO_ANULADO,
                motivo_anulacion=motivo,
                anulado_en=ahora,
                anulado_por=tenant.usuario_id,
                actualizado_por=tenant.usuario_id,
                actualizado_en=ahora,
            )
        )
        await self._s.execute(
            update(CobroFormaModel)
            .where(CobroFormaModel.cobro_id == cobro_id, CobroFormaModel.empresa_id == tenant.empresa_id)
            .values(vigente=False)
        )
        await self._s.flush()

    async def confirmar(self) -> None:
        await self._s.commit()

    async def revertir(self) -> None:
        await self._s.rollback()

    # ---------- lecturas ----------

    async def listar_base(
        self, tenant: ContextoTenant, filtros: FiltrosCobros, pagina: int, tamanio: int
    ) -> tuple[int, list[dict]]:
        condiciones = _condiciones(tenant, filtros)
        total = (
            await self._s.execute(
                select(func.count(P.c.id)).select_from(_join_listado()).where(and_(*condiciones))
            )
        ).scalar_one()
        consulta = (
            select(*self._columnas_listado())
            .select_from(_join_listado())
            .where(and_(*condiciones))
            .order_by(*_orden(filtros.orden))
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        return total, [_fila_base(r) for r in (await self._s.execute(consulta)).mappings().all()]

    async def todas_base(self, tenant: ContextoTenant, filtros: FiltrosCobros, limite: int) -> tuple[int, list[dict]]:
        condiciones = _condiciones(tenant, filtros)
        total = (
            await self._s.execute(
                select(func.count(P.c.id)).select_from(_join_listado()).where(and_(*condiciones))
            )
        ).scalar_one()
        consulta = (
            select(*self._columnas_listado())
            .select_from(_join_listado())
            .where(and_(*condiciones))
            .order_by(*_orden(filtros.orden))
            .limit(limite)
        )
        return total, [_fila_base(r) for r in (await self._s.execute(consulta)).mappings().all()]

    async def totales(self, tenant: ContextoTenant, filtros: FiltrosCobros) -> TotalesCobros:
        condiciones = _condiciones(tenant, filtros)
        monto = (
            await self._s.execute(
                select(func.coalesce(func.sum(P.c.total), CERO)).select_from(_join_listado()).where(and_(*condiciones))
            )
        ).scalar_one()
        return _totales(monto)

    @staticmethod
    def _columnas_listado() -> list:
        return [
            P.c.id,
            P.c.numero,
            P.c.cliente_id,
            _nombre_cliente().label("cliente_nombre"),
            CL.c.identificacion,
            CL.c.correo_fiscal.label("correo"),
            P.c.fecha,
            P.c.estado,
            P.c.descripcion,
            P.c.total,
            UC.c.nombre_completo.label("creado_por"),
            UP.c.nombre_completo.label("procesado_por"),
            P.c.creado_en,
            P.c.procesado_en,
        ]

    async def detalle_base(self, tenant: ContextoTenant, cobro_id: int) -> dict | None:
        consulta = (
            select(
                P.c.id,
                P.c.numero,
                P.c.cliente_id,
                _nombre_cliente().label("cliente_nombre"),
                CL.c.identificacion,
                P.c.fecha,
                P.c.descripcion,
                P.c.estado,
                P.c.total,
                P.c.procesado_en,
                UP.c.nombre_completo.label("procesado_por"),
                P.c.motivo_anulacion,
                P.c.anulado_en,
                UA.c.nombre_completo.label("anulado_por"),
                UC.c.nombre_completo.label("creado_por"),
                P.c.creado_en,
                UM.c.nombre_completo.label("actualizado_por"),
                P.c.actualizado_en,
                UE.c.nombre_completo.label("eliminado_por"),
                P.c.eliminado_en,
            )
            .select_from(
                _join_listado()
                .outerjoin(UA, UA.c.id == P.c.anulado_por)
                .outerjoin(UM, UM.c.id == P.c.actualizado_por)
                .outerjoin(UE, UE.c.id == P.c.eliminado_por)
            )
            .where(P.c.id == cobro_id, _filtro_tenant(tenant))
        )
        fila = (await self._s.execute(consulta)).mappings().one_or_none()
        return None if fila is None else dict(fila)

    async def formas_de_cobros(self, tenant: ContextoTenant, cobro_ids: list[int]) -> dict[int, list[FormaCobrado]]:
        if not cobro_ids:
            return {}
        consulta = (
            select(
                PF.c.id,
                PF.c.cobro_id,
                PF.c.forma_pago_id,
                FP.c.codigo,
                FP.c.nombre,
                PF.c.cuenta_bancaria_id,
                BC.c.nombre.label("banco"),
                CB.c.numero_cuenta,
                PF.c.numero_documento,
                PF.c.monto,
                PF.c.vigente,
            )
            .select_from(
                PF.join(FP, FP.c.id == PF.c.forma_pago_id)
                .outerjoin(CB, CB.c.id == PF.c.cuenta_bancaria_id)
                .outerjoin(BC, BC.c.id == CB.c.banco_id)
            )
            .where(PF.c.cobro_id.in_(cobro_ids), PF.c.empresa_id == tenant.empresa_id)
            .order_by(PF.c.id)
        )
        resultado: dict[int, list[FormaCobrado]] = {}
        for f in (await self._s.execute(consulta)).mappings().all():
            resultado.setdefault(f["cobro_id"], []).append(
                FormaCobrado(
                    id=f["id"],
                    forma_pago_id=f["forma_pago_id"],
                    forma_codigo=f["codigo"],
                    forma_nombre=f["nombre"],
                    cuenta_bancaria_id=f["cuenta_bancaria_id"],
                    banco_nombre=f["banco"],
                    numero_cuenta=f["numero_cuenta"],
                    numero_documento=f["numero_documento"],
                    monto=f["monto"],
                    vigente=f["vigente"],
                )
            )
        return resultado

    async def cuotas_de_cobros(
        self, tenant: ContextoTenant, cobro_ids: list[int]
    ) -> dict[int, list[tuple[int, Decimal]]]:
        if not cobro_ids:
            return {}
        consulta = (
            select(PC.c.cobro_id, PC.c.cuenta_por_cobrar_id, PC.c.monto)
            .where(PC.c.cobro_id.in_(cobro_ids), PC.c.empresa_id == tenant.empresa_id)
            .order_by(PC.c.id)
        )
        resultado: dict[int, list[tuple[int, Decimal]]] = {}
        for fila in (await self._s.execute(consulta)).all():
            resultado.setdefault(fila[0], []).append((fila[1], fila[2]))
        return resultado

    async def auditoria(
        self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None
    ) -> Pagina[FilaAuditoriaCobro]:
        condiciones = [_filtro_tenant(tenant)]
        if busqueda:
            patron = f"%{escapar_like(busqueda.upper())}%"
            condiciones.append(
                or_(
                    cast(P.c.numero, String).like(patron, escape=CARACTER_ESCAPE_LIKE),
                    func.upper(_nombre_cliente()).like(patron, escape=CARACTER_ESCAPE_LIKE),
                )
            )
        join = _join_listado()
        total = (await self._s.execute(select(func.count(P.c.id)).select_from(join).where(and_(*condiciones)))).scalar_one()
        consulta = (
            select(
                P.c.id,
                P.c.numero,
                UC.c.nombre_completo.label("creado_por"),
                P.c.creado_en,
                UM.c.nombre_completo.label("actualizado_por"),
                P.c.actualizado_en,
                UE.c.nombre_completo.label("eliminado_por"),
                P.c.eliminado_en,
            )
            .select_from(join.outerjoin(UM, UM.c.id == P.c.actualizado_por).outerjoin(UE, UE.c.id == P.c.eliminado_por))
            .where(and_(*condiciones))
            .order_by(P.c.numero.desc(), P.c.id.desc())
            .offset((pagina - 1) * tamanio)
            .limit(tamanio)
        )
        filas = [
            FilaAuditoriaCobro(
                cobro_id=f["id"],
                numero=f["numero"],
                creado_por=f["creado_por"],
                creado_en=f["creado_en"],
                actualizado_por=f["actualizado_por"],
                actualizado_en=f["actualizado_en"],
                eliminado_por=f["eliminado_por"],
                eliminado_en=f["eliminado_en"],
            )
            for f in (await self._s.execute(consulta)).mappings().all()
        ]
        return Pagina(elementos=filas, total=total, pagina=pagina, tamanio=tamanio)

    async def cobros_de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[dict]:
        """Filas (cuota_id, cobro_id, numero, fecha, monto, estado) de los cobros que tocan esas cuotas."""
        if not cuota_ids:
            return []
        consulta = (
            select(
                PC.c.cuenta_por_cobrar_id.label("cuota_id"),
                P.c.id.label("cobro_id"),
                P.c.numero,
                P.c.fecha,
                PC.c.monto,
                P.c.estado,
            )
            .select_from(PC.join(P, P.c.id == PC.c.cobro_id))
            .where(PC.c.cuenta_por_cobrar_id.in_(cuota_ids), PC.c.empresa_id == tenant.empresa_id)
            .order_by(P.c.id, PC.c.id)
        )
        return [dict(f) for f in (await self._s.execute(consulta)).mappings().all()]

    async def tiene_cobros_vigentes(self, tenant: ContextoTenant, cuota_ids: list[int]) -> bool:
        """True si alguna de las cuotas está afectada por un cobro PROCESADO y no eliminado."""
        if not cuota_ids:
            return False
        consulta = (
            select(func.count(PC.c.id))
            .select_from(PC.join(P, P.c.id == PC.c.cobro_id))
            .where(
                PC.c.cuenta_por_cobrar_id.in_(cuota_ids),
                PC.c.empresa_id == tenant.empresa_id,
                P.c.estado == reglas.ESTADO_PROCESADO,
                P.c.eliminado_en.is_(None),
            )
        )
        return (await self._s.execute(consulta)).scalar_one() > 0

    async def datos_empresa(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None, bytes | None]:
        fila = (
            await self._s.execute(
                select(empresas_ref.c.nombre, empresas_ref.c.ruc, empresas_ref.c.direccion, empresas_ref.c.logo).where(
                    empresas_ref.c.id == tenant.empresa_id
                )
            )
        ).one_or_none()
        if fila is None:
            return "", None, None, None
        return fila[0], fila[1], fila[2], fila[3]

    async def nombre_usuario(self, usuario_id: int) -> str | None:
        return (
            await self._s.execute(select(usuarios_ref.c.nombre_completo).where(usuarios_ref.c.id == usuario_id))
        ).scalar_one_or_none()


__all__ = ["SqlAlchemyCobrosRepositorio"]
