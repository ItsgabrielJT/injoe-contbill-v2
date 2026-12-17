from datetime import datetime
from typing import Any

from sqlalchemy import column, func, or_, select, table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalogos.application.dto import ContextoTenant, ListarCatalogoQuery
from app.modules.catalogos.domain import reglas
from app.modules.catalogos.domain.entities import Auditoria, Catalogo, RegistroCatalogo, SustentoTributario
from app.modules.catalogos.domain.exceptions import RegistroDuplicado, RegistroNoEncontrado
from app.modules.catalogos.infrastructure.persistence.models import (
    BancoModel,
    CuentaBancariaModel,
    GrupoProveedorModel,
    SustentoTributarioModel,
    TipoCreditoModel,
    FormaPagoModel,
    TipoRetencionModel,
)
from app.modules.catalogos.infrastructure.persistence.filtros import (
    ACTUALIZADOR,
    CREADOR,
    ELIMINADOR,
    condiciones_sql,
    orden_sql,
    unir_todo,
)
from app.modules.facturacion.infrastructure.persistence.models import FormaPagoSriModel
from app.modules.identidad.infrastructure.persistence.models import EmpresaModel, PuntoEmisionModel, UsuarioModel

_MODELOS = {
    Catalogo.TIPOS_CREDITO: TipoCreditoModel,
    Catalogo.GRUPOS_PROVEEDOR: GrupoProveedorModel,
    Catalogo.BANCOS: BancoModel,
    Catalogo.CUENTAS_BANCARIAS: CuentaBancariaModel,
    Catalogo.TIPOS_RETENCION: TipoRetencionModel,
    Catalogo.FORMAS_PAGO: FormaPagoModel,
}

_BUSQUEDA: dict[Catalogo, tuple[Any, ...]] = {
    Catalogo.TIPOS_CREDITO: (TipoCreditoModel.nombre,),
    Catalogo.GRUPOS_PROVEEDOR: (GrupoProveedorModel.codigo, GrupoProveedorModel.nombre, GrupoProveedorModel.descripcion),
    Catalogo.BANCOS: (BancoModel.nombre,),
    Catalogo.CUENTAS_BANCARIAS: (CuentaBancariaModel.numero_cuenta, BancoModel.nombre),
    Catalogo.TIPOS_RETENCION: (TipoRetencionModel.codigo_sri, TipoRetencionModel.nombre),
    Catalogo.FORMAS_PAGO: (FormaPagoModel.codigo, FormaPagoModel.nombre),
}

def _escapar_like(termino: str) -> str:
    return termino.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SqlAlchemyCatalogoRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _alcance(self, catalogo: Catalogo, tenant: ContextoTenant, incluir_eliminados: bool) -> list[Any]:
        modelo = _MODELOS[catalogo]
        filtros = [modelo.empresa_id == tenant.empresa_id, modelo.punto_emision_id == tenant.punto_emision_id]
        if not incluir_eliminados:
            filtros.append(modelo.eliminado_en.is_(None))
        return filtros

    def _consulta(self, catalogo: Catalogo) -> Any:
        modelo = _MODELOS[catalogo]
        columnas: list[Any] = [modelo, CREADOR.nombre_completo, ACTUALIZADOR.nombre_completo, ELIMINADOR.nombre_completo]
        if catalogo is Catalogo.CUENTAS_BANCARIAS:
            columnas.append(BancoModel.nombre)
        if catalogo is Catalogo.FORMAS_PAGO:
            columnas += [FormaPagoSriModel.codigo, FormaPagoSriModel.nombre]
        return unir_todo(select(*columnas), catalogo, modelo)

    def _a_registro(self, catalogo: Catalogo, fila: Any) -> RegistroCatalogo:
        modelo, creador, actualizador, eliminador, *extra = fila
        valores: dict[str, Any] = {campo: getattr(modelo, campo) for campo in reglas.CAMPOS_LECTURA[catalogo]}
        if catalogo is Catalogo.CUENTAS_BANCARIAS:
            valores["banco_nombre"] = extra[0]
        if catalogo is Catalogo.FORMAS_PAGO:
            valores["forma_pago_sri_codigo"], valores["forma_pago_sri_nombre"] = extra
            valores["es_sistema"] = reglas.es_forma_sistema(modelo.codigo)
        return RegistroCatalogo(
            id=modelo.id,
            empresa_id=modelo.empresa_id,
            punto_emision_id=modelo.punto_emision_id,
            activo=modelo.activo,
            valores=valores,
            auditoria=Auditoria(
                creado_por=modelo.creado_por,
                creado_en=modelo.creado_en,
                actualizado_por=modelo.actualizado_por,
                actualizado_en=modelo.actualizado_en,
                eliminado_por=modelo.eliminado_por,
                eliminado_en=modelo.eliminado_en,
                creado_por_nombre=creador,
                actualizado_por_nombre=actualizador,
                eliminado_por_nombre=eliminador,
            ),
        )

    async def _cargar(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> RegistroCatalogo:
        registro = await self.obtener(catalogo, registro_id, tenant, incluir_eliminados=True)
        if registro is None:
            raise RegistroNoEncontrado()
        return registro

    async def _modelo_vigente(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> Any:
        modelo = _MODELOS[catalogo]
        resultado = await self.session.execute(
            select(modelo).where(modelo.id == registro_id, *self._alcance(catalogo, tenant, False))
        )
        registro = resultado.scalar_one_or_none()
        if registro is None:
            raise RegistroNoEncontrado()
        return registro

    async def _confirmar(self) -> None:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise RegistroDuplicado() from exc

    async def listar(
        self,
        catalogo: Catalogo,
        tenant: ContextoTenant,
        query: ListarCatalogoQuery,
        incluir_eliminados: bool = False,
    ) -> tuple[list[RegistroCatalogo], int]:
        modelo = _MODELOS[catalogo]
        filtros = self._alcance(catalogo, tenant, incluir_eliminados)
        if query.activo is not None:
            filtros.append(modelo.activo == query.activo)
        termino = (query.search or "").strip()
        if termino:
            patron = f"%{_escapar_like(termino)}%"
            filtros.append(or_(*[campo.ilike(patron, escape="\\") for campo in _BUSQUEDA[catalogo]]))

        filtros += condiciones_sql(catalogo, modelo, query.condiciones)

        conteo = unir_todo(select(func.count(modelo.id)).select_from(modelo), catalogo, modelo).where(*filtros)
        total = (await self.session.execute(conteo)).scalar_one()

        stmt = (
            self._consulta(catalogo)
            .where(*filtros)
            .order_by(*orden_sql(catalogo, modelo, query.orden))
            .offset((query.page - 1) * query.size)
            .limit(query.size)
            .execution_options(populate_existing=True)
        )
        filas = (await self.session.execute(stmt)).all()
        return [self._a_registro(catalogo, fila) for fila in filas], total

    async def obtener(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        incluir_eliminados: bool = False,
    ) -> RegistroCatalogo | None:
        modelo = _MODELOS[catalogo]
        stmt = (
            self._consulta(catalogo)
            .where(modelo.id == registro_id, *self._alcance(catalogo, tenant, incluir_eliminados))
            .execution_options(populate_existing=True)
        )
        fila = (await self.session.execute(stmt)).first()
        return self._a_registro(catalogo, fila) if fila else None

    async def existe_clave(
        self,
        catalogo: Catalogo,
        clave: dict[str, Any],
        tenant: ContextoTenant,
        excluir_id: int | None,
    ) -> bool:
        modelo = _MODELOS[catalogo]
        # Formas de pago: la unique de BD (empresa, punto, código) no excluye eliminados; la comprobación tampoco.
        incluir_eliminados = catalogo is Catalogo.FORMAS_PAGO
        filtros = self._alcance(catalogo, tenant, incluir_eliminados) + [
            getattr(modelo, campo) == valor for campo, valor in clave.items()
        ]
        if excluir_id is not None:
            filtros.append(modelo.id != excluir_id)
        resultado = await self.session.execute(select(modelo.id).where(*filtros).limit(1))
        return resultado.first() is not None

    async def forma_pago_sri_activa(self, forma_pago_sri_id: int) -> bool:
        resultado = await self.session.execute(
            select(FormaPagoSriModel.id)
            .where(FormaPagoSriModel.id == forma_pago_sri_id, FormaPagoSriModel.activo.is_(True))
            .limit(1)
        )
        return resultado.first() is not None

    async def en_uso(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> bool:
        """Despacha al chequeo de uso del catálogo. Punto de extensión: registrar aquí los chequeos de
        tipos de crédito (facturas, compras) y tipos de retención (compras) cuando existan esas tablas."""
        verificador = self._verificadores_uso().get(catalogo)
        if verificador is None:
            return False
        return await verificador(registro_id, tenant)

    def _verificadores_uso(self) -> dict[Catalogo, Any]:
        return {
            Catalogo.GRUPOS_PROVEEDOR: self._grupo_con_proveedores,
            Catalogo.BANCOS: self._banco_con_cuentas,
            Catalogo.TIPOS_CREDITO: self._tipo_credito_en_compras,
            Catalogo.TIPOS_RETENCION: self._tipo_retencion_en_compras,
        }

    async def _tipo_credito_en_compras(self, registro_id: int, tenant: ContextoTenant) -> bool:
        compras = table(
            "compras",
            column("empresa_id"),
            column("punto_emision_id"),
            column("tipo_credito_id"),
            column("eliminado_en"),
        )
        stmt = select(func.count()).select_from(compras).where(
            compras.c.tipo_credito_id == registro_id,
            compras.c.eliminado_en.is_(None),
            compras.c.empresa_id == tenant.empresa_id,
            compras.c.punto_emision_id == tenant.punto_emision_id,
        )
        return (await self.session.execute(stmt)).scalar_one() > 0

    async def _tipo_retencion_en_compras(self, registro_id: int, tenant: ContextoTenant) -> bool:
        retenciones = table("compras_retenciones", column("compra_id"), column("tipo_retencion_id"))
        compras = table(
            "compras",
            column("id"),
            column("empresa_id"),
            column("punto_emision_id"),
            column("eliminado_en"),
        )
        stmt = (
            select(func.count())
            .select_from(retenciones.join(compras, compras.c.id == retenciones.c.compra_id))
            .where(
                retenciones.c.tipo_retencion_id == registro_id,
                compras.c.eliminado_en.is_(None),
                compras.c.empresa_id == tenant.empresa_id,
                compras.c.punto_emision_id == tenant.punto_emision_id,
            )
        )
        return (await self.session.execute(stmt)).scalar_one() > 0

    async def _grupo_con_proveedores(self, registro_id: int, tenant: ContextoTenant) -> bool:
        proveedores = table(
            "proveedores",
            column("id"),
            column("empresa_id"),
            column("punto_emision_id"),
            column("grupo_proveedor_id"),
        )
        stmt = select(func.count()).select_from(proveedores).where(
            proveedores.c.grupo_proveedor_id == registro_id,
            proveedores.c.empresa_id == tenant.empresa_id,
            proveedores.c.punto_emision_id == tenant.punto_emision_id,
        )
        return (await self.session.execute(stmt)).scalar_one() > 0

    async def _banco_con_cuentas(self, registro_id: int, tenant: ContextoTenant) -> bool:
        stmt = select(func.count(CuentaBancariaModel.id)).where(
            CuentaBancariaModel.banco_id == registro_id,
            CuentaBancariaModel.eliminado_en.is_(None),
            CuentaBancariaModel.empresa_id == tenant.empresa_id,
            CuentaBancariaModel.punto_emision_id == tenant.punto_emision_id,
        )
        return (await self.session.execute(stmt)).scalar_one() > 0

    async def _siguiente_codigo_grupo(self, tenant: ContextoTenant) -> str:
        # Bloquea el punto de emisión hasta el commit: dos altas simultáneas no obtienen el mismo número.
        await self.session.execute(
            select(PuntoEmisionModel.id).where(PuntoEmisionModel.id == tenant.punto_emision_id).with_for_update()
        )
        codigos = (
            await self.session.execute(
                select(GrupoProveedorModel.codigo).where(
                    GrupoProveedorModel.empresa_id == tenant.empresa_id,
                    GrupoProveedorModel.punto_emision_id == tenant.punto_emision_id,
                )
            )
        ).scalars().all()
        numeros = [numero for numero in (reglas.numero_de_codigo_grupo(codigo) for codigo in codigos) if numero]
        return reglas.codigo_grupo((max(numeros) if numeros else 0) + 1)

    async def crear(
        self,
        catalogo: Catalogo,
        tenant: ContextoTenant,
        valores: dict[str, Any],
        activo: bool,
    ) -> RegistroCatalogo:
        datos = dict(valores)
        if catalogo is Catalogo.GRUPOS_PROVEEDOR:
            datos["codigo"] = await self._siguiente_codigo_grupo(tenant)
        modelo = _MODELOS[catalogo](
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            activo=activo,
            creado_por=tenant.usuario_id,
            **datos,
        )
        self.session.add(modelo)
        await self._confirmar()
        return await self._cargar(catalogo, modelo.id, tenant)

    async def actualizar(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        valores: dict[str, Any],
    ) -> RegistroCatalogo:
        modelo = await self._modelo_vigente(catalogo, registro_id, tenant)
        for campo, valor in valores.items():
            setattr(modelo, campo, valor)
        modelo.actualizado_por = tenant.usuario_id
        modelo.actualizado_en = func.now()
        await self._confirmar()
        return await self._cargar(catalogo, registro_id, tenant)

    async def cambiar_activo(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        activo: bool,
    ) -> RegistroCatalogo:
        modelo = await self._modelo_vigente(catalogo, registro_id, tenant)
        modelo.activo = activo
        modelo.actualizado_por = tenant.usuario_id
        modelo.actualizado_en = func.now()
        await self._confirmar()
        return await self._cargar(catalogo, registro_id, tenant)

    async def eliminar(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> None:
        modelo = await self._modelo_vigente(catalogo, registro_id, tenant)
        modelo.eliminado_por = tenant.usuario_id
        modelo.eliminado_en = func.now()
        if catalogo is Catalogo.FORMAS_PAGO:
            modelo.activo = False
        await self._confirmar()

    async def nombres(self, catalogo: Catalogo, ids: list[int], tenant: ContextoTenant) -> dict[int, str]:
        if not ids:
            return {}
        modelo = _MODELOS[catalogo]
        campo = modelo.nombre
        resultado = await self.session.execute(
            select(modelo.id, campo).where(modelo.id.in_(ids), *self._alcance(catalogo, tenant, False))
        )
        return {fila[0]: fila[1] for fila in resultado.all()}

    async def datos_encabezado(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None, bytes | None]:
        empresa = (
            await self.session.execute(
                select(EmpresaModel.nombre, EmpresaModel.ruc, EmpresaModel.logo).where(EmpresaModel.id == tenant.empresa_id)
            )
        ).first()
        usuario = (
            await self.session.execute(select(UsuarioModel.nombre_completo).where(UsuarioModel.id == tenant.usuario_id))
        ).scalar_one_or_none()
        return (empresa[0] if empresa else "", empresa[1] if empresa else None, usuario, empresa[2] if empresa else None)

    async def listar_sustentos(self, query: ListarCatalogoQuery) -> tuple[list[SustentoTributario], int]:
        filtros: list[Any] = []
        if query.activo is not None:
            filtros.append(SustentoTributarioModel.activo == query.activo)
        termino = (query.search or "").strip()
        if termino:
            patron = f"%{_escapar_like(termino)}%"
            filtros.append(
                or_(
                    SustentoTributarioModel.codigo.ilike(patron, escape="\\"),
                    SustentoTributarioModel.descripcion.ilike(patron, escape="\\"),
                )
            )
        total = (
            await self.session.execute(select(func.count(SustentoTributarioModel.id)).where(*filtros))
        ).scalar_one()
        stmt = (
            select(SustentoTributarioModel)
            .where(*filtros)
            .order_by(SustentoTributarioModel.codigo)
            .offset((query.page - 1) * query.size)
            .limit(query.size)
        )
        modelos = (await self.session.execute(stmt)).scalars().all()
        return [self._a_sustento(modelo) for modelo in modelos], total

    async def obtener_sustento(self, sustento_id: int) -> SustentoTributario | None:
        modelo = await self.session.get(SustentoTributarioModel, sustento_id)
        return self._a_sustento(modelo) if modelo else None

    def _a_sustento(self, modelo: SustentoTributarioModel) -> SustentoTributario:
        creado: datetime | None = modelo.creado_en
        return SustentoTributario(
            id=modelo.id,
            codigo=modelo.codigo,
            descripcion=modelo.descripcion,
            activo=modelo.activo,
            creado_en=creado,
        )
