"""Ciclo de vida del comprobante: eliminar (solo PENDIENTE), registrar proveedores en lote, enviar a Compras (HU-08, HU-10, HU-11).

- Lotes (registro de proveedores y envío): cada fila en su propia transacción, con resultado por fila.
- Envío a Compras: borrador con CrearBorradorCompraUseCase de compras, con el tipo de crédito CONTADO del punto
  (decisión 1). Todo se confirma junto con el enlace comprobante↔compra.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.application.dto import FilaRegistroProveedor
from app.modules.comprobantes_recibidos.domain import reglas
from app.modules.comprobantes_recibidos.domain.exceptions import (
    ComprobanteNoEncontrado,
    ComprobanteRecibidoError,
    ItemsNoHomologados,
    ProveedorNoRegistrado,
    SoloPendientesEliminables,
    TarifaIvaNoCompatible,
    TipoCreditoContadoInactivo,
    YaEnviadoACompras,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ComprobanteRecibidoEventoModel,
    ComprobanteRecibidoModel,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import RepositorioComprobantes
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorios_atomicos import (
    ProveedorRepositorioAtomico,
)
from app.modules.compras.application.dto import CompraEntrada, ContextoTenant, ItemEntrada
from app.modules.compras.application.use_cases.compras import CrearBorradorCompraUseCase
from app.modules.compras.domain.importacion import redondear_dos, redondear_seis
from app.modules.compras.infrastructure.persistence.importacion_repository import (
    ImportacionRepository,
    RepositorioCompraAtomico,
)
from app.modules.proveedores.application.dto import ContextoTenant as ContextoProveedores
from app.modules.proveedores.application.dto import CrearProveedorCommand
from app.modules.proveedores.application.use_cases.proveedores import CrearProveedorUseCase
from app.modules.proveedores.domain.entities import TipoPersona
from app.modules.proveedores.infrastructure.geo_catalogo import GeoCatalogoDpa
from app.modules.proveedores.infrastructure.grupos_reader import SqlAlchemyGrupoProveedorReader
from app.modules.proveedores.infrastructure.tipos_retencion_reader import SqlAlchemyTipoRetencionReader
from app.shared.domain.exceptions import ErrorDeDominio
from app.shared.infrastructure.reloj import ahora as ahora_ecuador
from app.shared.infrastructure.reloj import hoy as hoy_ecuador

MOTIVO_REGISTRO_INESPERADO = "No se pudo registrar el proveedor"
MOTIVO_BORRADOR_INESPERADO = "No se pudo crear el borrador de compra"


@dataclass(frozen=True)
class ResultadoFila:
    id: str | int
    ok: bool
    motivo: str | None = None


class _RelojEcuador:
    def hoy(self):
        return hoy_ecuador()

    def ahora(self):
        return ahora_ecuador()


class CasoCiclo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RepositorioComprobantes(session)

    # ---------- eliminar ----------

    async def eliminar(self, tenant: ContextoTenant, comprobante_id: int) -> None:
        comprobante = await self.repo.obtener(tenant.empresa_id, tenant.punto_emision_id, comprobante_id, bloquear=True)
        if comprobante is None:
            raise ComprobanteNoEncontrado()
        if comprobante.estado != reglas.ESTADO_PENDIENTE:
            raise SoloPendientesEliminables()
        items = await self.repo.items(comprobante.id)
        anteriores = {
            "estado": comprobante.estado,
            "ruc_emisor": comprobante.ruc_emisor,
            "numero_documento": comprobante.numero_documento,
            "importe_total": str(comprobante.importe_total),
            "items": len(items),
        }
        self._evento(tenant, "ELIMINAR", comprobante.id, comprobante.numero_autorizacion, anteriores, None)
        await self.repo.eliminar(comprobante)
        await self.session.commit()

    # ---------- registro de proveedores ----------

    async def registrar_proveedores(self, tenant: ContextoTenant, filas: list[FilaRegistroProveedor]) -> list[ResultadoFila]:
        resultados: list[ResultadoFila] = []
        for fila in filas:
            try:
                await self._registrar_uno(tenant, fila)
                await self.session.commit()
                resultados.append(ResultadoFila(fila.identificacion, True, None))
            except ErrorDeDominio as exc:
                await self.session.rollback()
                resultados.append(ResultadoFila(fila.identificacion, False, exc.mensaje))
            except Exception:
                await self.session.rollback()
                resultados.append(ResultadoFila(fila.identificacion, False, MOTIVO_REGISTRO_INESPERADO))
        return resultados

    async def _registrar_uno(self, tenant: ContextoTenant, fila: FilaRegistroProveedor) -> None:
        caso = CrearProveedorUseCase(
            ProveedorRepositorioAtomico(self.session),
            SqlAlchemyGrupoProveedorReader(self.session),
            GeoCatalogoDpa(),
            SqlAlchemyTipoRetencionReader(self.session),
        )
        proveedor = await caso.execute(
            CrearProveedorCommand(
                identificacion=fila.identificacion,
                nombres=fila.nombres,
                tipo_persona=TipoPersona(fila.tipo_persona),
                razon_social=fila.razon_social,
                direccion=fila.direccion,
                telefono=fila.telefono,
                correo=fila.correo,
                activo=fila.activo,
                grupo_proveedor_id=fila.grupo_proveedor_id,
            ),
            ContextoProveedores(empresa_id=tenant.empresa_id, punto_emision_id=tenant.punto_emision_id),
        )
        for comprobante_id, numero_autorizacion in await self._comprobantes_del_ruc(tenant, fila.identificacion):
            self._evento(tenant, "REGISTRAR_PROVEEDOR", comprobante_id, numero_autorizacion,
                         {"proveedor_id": None}, {"proveedor_id": proveedor.id})
        await self._sincronizar_homologados(tenant, fila.identificacion, proveedor.id)

    async def _sincronizar_homologados(self, tenant: ContextoTenant, ruc: str, proveedor_id: int) -> None:
        """HU-08: memoria de códigos (codigos_producto_proveedor) y precio de compra de los ítems ya homologados
        de comprobantes de ese RUC. El precio solo para productos, con precio unitario > 0."""
        importacion = ImportacionRepository(self.session)
        items = await self.repo.items_homologados_del_ruc(tenant.empresa_id, tenant.punto_emision_id, ruc)
        for item in items:
            if item.codigo_principal:
                await importacion.guardar_homologacion(
                    tenant, proveedor_id, item.codigo_principal, item.producto_id, item.servicio_id
                )
            if item.producto_id is not None and item.precio_unitario > 0:
                await self.repo.upsert_precio_compra(
                    proveedor_id, item.producto_id, redondear_dos(item.precio_unitario), ahora_ecuador()
                )

    async def _comprobantes_del_ruc(self, tenant: ContextoTenant, ruc: str) -> list[tuple[int, str]]:
        filas = await self.session.execute(
            select(ComprobanteRecibidoModel.id, ComprobanteRecibidoModel.numero_autorizacion).where(
                ComprobanteRecibidoModel.empresa_id == tenant.empresa_id,
                ComprobanteRecibidoModel.punto_emision_id == tenant.punto_emision_id,
                ComprobanteRecibidoModel.ruc_emisor == ruc,
            )
        )
        return [(f[0], f[1]) for f in filas.all()]

    # ---------- envío a Compras ----------

    async def enviar_compras(self, tenant: ContextoTenant, comprobante_ids: list[int]) -> list[ResultadoFila]:
        resultados: list[ResultadoFila] = []
        for comprobante_id in comprobante_ids:
            try:
                await self._enviar_uno(tenant, comprobante_id)
                await self.session.commit()
                resultados.append(ResultadoFila(comprobante_id, True, None))
            except ComprobanteRecibidoError as exc:
                await self.session.rollback()
                resultados.append(ResultadoFila(comprobante_id, False, exc.mensaje))
            except ErrorDeDominio as exc:
                await self.session.rollback()
                resultados.append(ResultadoFila(comprobante_id, False, exc.mensaje))
            except Exception:
                await self.session.rollback()
                resultados.append(ResultadoFila(comprobante_id, False, MOTIVO_BORRADOR_INESPERADO))
        return resultados

    async def _enviar_uno(self, tenant: ContextoTenant, comprobante_id: int) -> int:
        comprobante = await self.repo.obtener(tenant.empresa_id, tenant.punto_emision_id, comprobante_id, bloquear=True)
        if comprobante is None:
            raise ComprobanteNoEncontrado()
        if comprobante.estado == reglas.ESTADO_REGISTRADO:
            raise YaEnviadoACompras()
        if comprobante.estado != reglas.ESTADO_HOMOLOGADO:
            raise ItemsNoHomologados()
        proveedor_id = await self.repo.proveedor_id(tenant.empresa_id, comprobante.punto_emision_id, comprobante.ruc_emisor)
        if proveedor_id is None:
            raise ProveedorNoRegistrado()
        credito_id = await self.repo.credito_contado_id(tenant.empresa_id, comprobante.punto_emision_id)
        if credito_id is None:
            raise TipoCreditoContadoInactivo()

        items = []
        for item in await self.repo.items(comprobante.id):
            if not reglas.esta_homologado(item.producto_id, item.servicio_id):
                raise ItemsNoHomologados()
            tipo = reglas.tipo_iva_del_item(item.codigo_porcentaje, item.tarifa_iva)
            if tipo is None:
                raise TarifaIvaNoCompatible()
            items.append(
                ItemEntrada(
                    producto_id=item.producto_id,
                    servicio_id=item.servicio_id,
                    bodega_id=None,
                    codigo=item.codigo_principal,
                    descripcion=item.descripcion,
                    cantidad=redondear_seis(item.cantidad),
                    precio_unitario=redondear_seis(item.precio_unitario),
                    descuento_porcentaje=reglas.descuento_porcentaje(item.descuento, item.cantidad, item.precio_unitario),
                    tipo_impuesto=tipo.value,
                )
            )

        tenant_compra = ContextoTenant(
            empresa_id=tenant.empresa_id,
            punto_emision_id=comprobante.punto_emision_id,
            usuario_id=tenant.usuario_id,
        )
        entrada = CompraEntrada(
            numero_documento=comprobante.numero_documento,
            proveedor_id=proveedor_id,
            fecha_emision=comprobante.fecha_emision,
            items=items,
            tipo_credito_id=credito_id,
            numero_autorizacion=comprobante.numero_autorizacion,
            fecha_autorizacion_sri=comprobante.fecha_autorizacion,
        )
        creada = await CrearBorradorCompraUseCase(RepositorioCompraAtomico(self.session), _RelojEcuador()).execute(
            entrada, tenant_compra
        )
        if comprobante.xml_contenido:
            await ImportacionRepository(self.session).fijar_xml(tenant_compra, creada.id, comprobante.xml_contenido)
        comprobante.compra_id = creada.id
        comprobante.estado = reglas.ESTADO_REGISTRADO
        comprobante.actualizado_por = tenant.usuario_id
        comprobante.actualizado_en = ahora_ecuador()
        self._evento(tenant, "ENVIAR_COMPRAS", comprobante.id, comprobante.numero_autorizacion,
                     {"estado": reglas.ESTADO_HOMOLOGADO},
                     {"estado": reglas.ESTADO_REGISTRADO, "compra_id": creada.id})
        await self.repo.flush()
        return creada.id

    # ---------- auxiliares ----------

    def _evento(self, tenant: ContextoTenant, accion: str, comprobante_id: int | None, clave: str | None,
                anteriores: dict | None, nuevos: dict | None) -> None:
        self.repo.agregar(
            ComprobanteRecibidoEventoModel(
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                comprobante_id=comprobante_id,
                numero_autorizacion=clave,
                accion=accion,
                valores_anteriores=anteriores,
                valores_nuevos=nuevos,
                usuario_id=tenant.usuario_id,
            )
        )

