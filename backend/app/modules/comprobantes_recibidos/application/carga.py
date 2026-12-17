"""Casos de uso de carga: XML subido, claves de acceso, creación del job TXT y reconsulta del XML (HU-01, HU-02, HU-09).

Reglas:
- Cada fila (XML, clave o línea) se confirma en su propia transacción: un fallo no afecta a las demás.
- La consulta al SRI se hace fuera de la transacción de guardado.
- La creación de un comprobante desde un XML aplica receptor, clave duplicada y memoria de códigos (HU-07).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.application.dto import CREADO, ERROR, OMITIDO, ContextoCarga, Resultado
from app.modules.comprobantes_recibidos.domain import reglas
from app.modules.comprobantes_recibidos.domain.exceptions import (
    ArchivoSuperaLimite,
    ClaveInvalida,
    ClaveNoCoincideXml,
    ComprobanteNoEncontrado,
    ComprobanteRecibidoError,
    ReceptorNoCorresponde,
    SriNoDisponible,
    SriNoVerificado,
    XmlNoCoincideAutorizacion,
    XmlNoCorrespondeComprobante,
    XmlNoFactura,
    YaCreada,
)
from app.modules.comprobantes_recibidos.domain.txt import MAX_TXT_BYTES, FilaTxt, parsear_txt
from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ACCIONES_EVENTO,
    ComprobanteRecibidoEventoModel,
    ComprobanteRecibidoImportJobLineaModel,
    ComprobanteRecibidoImportJobModel,
    ComprobanteRecibidoItemModel,
    ComprobanteRecibidoModel,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import RepositorioComprobantes
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio_jobs import RepositorioJobs
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import (
    SriAuthorization,
    consultar_sri_limitado,
)
from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.domain.exceptions import XmlInvalido
from app.modules.compras.domain.importacion import DatosComprobante, leer_xml
from app.modules.compras.infrastructure.persistence.importacion_repository import ImportacionRepository
from app.shared.domain.exceptions import ErrorDeDominio
from app.shared.infrastructure.reloj import ahora as ahora_ecuador

MAX_ARCHIVOS_XML = 20
MAX_CLAVES = 50
MAX_BYTES_XML = 2 * 1024 * 1024
MOTIVO_SRI = "No se pudo consultar el SRI"
MOTIVO_INESPERADO = "Error inesperado al procesar la línea"
MOTIVO_CLAVE_FORMATO = "La clave de acceso debe tener 49 dígitos"


class ClienteSri(Protocol):
    async def fetch(self, access_key: str) -> SriAuthorization | None: ...


MAX_DETALLES_ADICIONALES = 20
MAX_TEXTO_DETALLE = 300


def _detalles_json(detalles: tuple[tuple[str, str], ...]) -> list[dict] | None:
    """detallesAdicionales acotados (B5): máximo 20 elementos y 300 caracteres por nombre y valor."""
    lista = [
        {"nombre": n[:MAX_TEXTO_DETALLE], "valor": v[:MAX_TEXTO_DETALLE]}
        for n, v in detalles[:MAX_DETALLES_ADICIONALES]
    ]
    return lista or None


def _recortar(valor: str | None, largo: int) -> str | None:
    if valor is None:
        return None
    return valor[:largo]


def _clave_de(datos: DatosComprobante) -> str:
    return datos.numero_autorizacion or datos.clave_acceso or ""


def leer_factura(data: bytes) -> DatosComprobante:
    """XML de factura válido o XmlNoFactura. No aplica reglas de empresa."""
    try:
        datos = leer_xml(data)
    except (ErrorDeDominio, XmlInvalido):
        raise XmlNoFactura()
    if datos.formato != "XML" or not datos.xml_content:
        raise XmlNoFactura()
    if not datos.emisor_ruc or datos.fecha_emision is None or not datos.numero_documento:
        raise XmlNoFactura()
    return datos


def _coincide_con_autorizacion(subido: DatosComprobante, autorizado: DatosComprobante) -> bool:
    """RUC emisor, RUC/cédula del comprador e importe total deben coincidir con lo autorizado por el SRI."""
    return (
        subido.emisor_ruc == autorizado.emisor_ruc
        and (subido.comprador_identificacion or "") == (autorizado.comprador_identificacion or "")
        and subido.totales.get("total") == autorizado.totales.get("total")
    )


def _fecha_autorizacion(valor: datetime | None) -> datetime | None:
    if valor is None or valor.tzinfo is not None:
        return valor
    return valor.replace(tzinfo=ahora_ecuador().tzinfo)


class CasoCarga:
    """Alta de comprobantes desde XML, claves o el job TXT. Las confirmaciones las hace cada método."""

    def __init__(self, session: AsyncSession, cliente_sri: ClienteSri) -> None:
        self.session = session
        self.repo = RepositorioComprobantes(session)
        self.jobs = RepositorioJobs(session)
        self.importacion = ImportacionRepository(session)
        self.cliente_sri = cliente_sri

    # ---------- alta de un comprobante (sin confirmar) ----------

    async def crear_desde_datos(
        self,
        ctx: ContextoCarga,
        datos: DatosComprobante,
        *,
        clave: str,
        fecha_autorizacion: datetime | None,
        job_id: int | None,
    ) -> int:
        """Crea cabecera, ítems y evento CARGAR. Lanza el error de dominio que corresponda. No confirma."""
        tenant = ctx.tenant
        if await self.repo.clave_existe(tenant.empresa_id, clave):
            raise YaCreada()
        if not reglas.receptor_corresponde(ctx.ruc_empresa, datos.comprador_identificacion):
            raise ReceptorNoCorresponde()
        if not clave or not reglas.PATRON_CLAVE.fullmatch(clave):
            raise ClaveInvalida()

        proveedor_id = await self.repo.proveedor_id(tenant.empresa_id, tenant.punto_emision_id, datos.emisor_ruc)
        comprobante = ComprobanteRecibidoModel(
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            tipo_comprobante=reglas.TIPO_FACTURA,
            numero_documento=datos.numero_documento,
            fecha_emision=datos.fecha_emision,
            fecha_autorizacion=_fecha_autorizacion(fecha_autorizacion),
            numero_autorizacion=clave,
            ruc_emisor=_recortar(datos.emisor_ruc, 13),
            razon_social_emisor=_recortar(datos.emisor_razon_social or datos.emisor_ruc, 255),
            direccion_establecimiento=_recortar(datos.direccion_establecimiento, 500),
            identificacion_receptor=_recortar(datos.comprador_identificacion or ctx.ruc_empresa, 13),
            valor_sin_impuestos=Decimal("0"),
            impuestos=Decimal("0"),
            importe_total=datos.totales.get("total", Decimal("0")),
            estado=reglas.ESTADO_PENDIENTE,
            xml_contenido=datos.xml_content,
            import_job_id=job_id,
            creado_por=tenant.usuario_id,
        )
        self.repo.agregar(comprobante)
        await self.repo.flush()

        for linea in datos.lineas:
            if linea.cantidad <= 0:
                raise XmlNoFactura()
            producto_id, servicio_id = await self._memoria(tenant, proveedor_id, linea.codigo_principal)
            precio_sin_impuesto = reglas.precio_sin_impuesto(linea.cantidad, linea.precio_unitario, linea.descuento)
            self.repo.agregar(
                ComprobanteRecibidoItemModel(
                    comprobante_id=comprobante.id,
                    numero_linea=linea.numero_linea,
                    codigo_principal=_recortar(linea.codigo_principal, 50),
                    codigo_auxiliar=_recortar(linea.codigo_auxiliar, 50),
                    descripcion=_recortar(linea.descripcion, 500),
                    cantidad=linea.cantidad,
                    precio_unitario=linea.precio_unitario,
                    descuento=linea.descuento,
                    precio_sin_impuesto=precio_sin_impuesto,
                    tarifa_iva=reglas.tarifa_iva(linea.codigo_porcentaje),
                    impuesto=linea.valor_impuesto or Decimal("0"),
                    codigo_impuesto=_recortar(linea.codigo_impuesto, 10),
                    codigo_porcentaje=_recortar(linea.codigo_porcentaje, 4),
                    detalles_adicionales=_detalles_json(linea.detalles_adicionales) or None,
                    producto_id=producto_id,
                    servicio_id=servicio_id,
                )
            )
        await self.repo.flush()

        items = await self.repo.items(comprobante.id)
        comprobante.valor_sin_impuestos = sum((i.precio_sin_impuesto for i in items), Decimal("0"))
        comprobante.impuestos = sum((i.impuesto for i in items), Decimal("0"))
        total, homologados = len(items), sum(1 for i in items if reglas.esta_homologado(i.producto_id, i.servicio_id))
        comprobante.estado = reglas.derivar_estado(total, homologados)
        self._evento(ctx, "CARGAR", comprobante.id, clave, None, {"estado": comprobante.estado, "items": total, "import_job_id": job_id})
        await self.repo.flush()
        return comprobante.id

    async def _memoria(self, tenant: ContextoTenant, proveedor_id: int | None, codigo: str | None) -> tuple[int | None, int | None]:
        """HU-07: código principal ya homologado para el proveedor del punto → producto o servicio."""
        if proveedor_id is None or not codigo:
            return None, None
        fila = await self.importacion.homologacion(tenant, proveedor_id, codigo)
        if fila is None:
            return None, None
        return fila["producto_id"], fila["servicio_id"]

    def _evento(self, ctx: ContextoCarga, accion: str, comprobante_id: int | None, clave: str | None,
                anteriores: dict | None, nuevos: dict | None) -> None:
        assert accion in ACCIONES_EVENTO, accion
        self.repo.agregar(
            ComprobanteRecibidoEventoModel(
                empresa_id=ctx.tenant.empresa_id,
                punto_emision_id=ctx.tenant.punto_emision_id,
                comprobante_id=comprobante_id,
                numero_autorizacion=clave,
                accion=accion,
                valores_anteriores=anteriores,
                valores_nuevos=nuevos,
                usuario_id=ctx.tenant.usuario_id,
            )
        )

    # ---------- XML subido ----------

    async def cargar_xml(self, ctx: ContextoCarga, nombre: str, data: bytes) -> Resultado:
        """Un archivo XML. Confirma su transacción o la revierte. Nunca lanza por datos de la fila."""
        if len(data) > MAX_BYTES_XML:
            return Resultado(ERROR, ArchivoSuperaLimite.default_message)
        try:
            datos = leer_factura(data)
            clave = _clave_de(datos)
            if not reglas.PATRON_CLAVE.fullmatch(clave):
                return Resultado(ERROR, ClaveInvalida.default_message)
            numero = datos.numero_documento.split("-")
            if len(numero) != 3:
                raise XmlNoFactura()
            if not reglas.clave_corresponde_documento(
                clave,
                fecha_emision=datos.fecha_emision,
                ruc=datos.emisor_ruc,
                establecimiento=numero[0],
                punto_emision=numero[1],
                secuencial=numero[2],
                clave_del_xml=datos.clave_acceso,
            ):
                return Resultado(ERROR, ClaveNoCoincideXml.default_message)
            if await self.repo.clave_existe(ctx.tenant.empresa_id, clave):
                return Resultado(OMITIDO, YaCreada.default_message)
            # Verificación fail-closed contra el SRI (como disar): se libera la transacción antes de la llamada.
            await self.session.commit()
            autorizacion = await self._consultar_sri(clave)
            if autorizacion is None:
                return Resultado(ERROR, SriNoVerificado.default_message)
            autorizado = leer_factura(autorizacion.comprobante_xml.strip().encode("utf-8"))
            if not _coincide_con_autorizacion(datos, autorizado):
                return Resultado(ERROR, XmlNoCoincideAutorizacion.default_message)
            id_creado = await self.crear_desde_datos(
                ctx,
                autorizado,
                clave=clave,
                fecha_autorizacion=autorizacion.fecha_autorizacion or autorizado.fecha_autorizacion_sri,
                job_id=None,
            )
            await self.session.commit()
            return Resultado(CREADO, id=id_creado)
        except ComprobanteRecibidoError as exc:
            await self.session.rollback()
            return Resultado(ERROR, exc.mensaje)
        except Exception:
            await self.session.rollback()
            return Resultado(ERROR, "No se pudo guardar el comprobante")

    async def cargar_xmls(self, ctx: ContextoCarga, archivos: list[tuple[str, bytes]]) -> list[tuple[str, Resultado]]:
        if len(archivos) > MAX_ARCHIVOS_XML:
            raise ComprobanteRecibidoError("Máximo 20 archivos XML por solicitud")
        return [(nombre, await self.cargar_xml(ctx, nombre, data)) for nombre, data in archivos]

    # ---------- claves de acceso ----------

    async def cargar_claves(self, ctx: ContextoCarga, claves: list[str]) -> list[tuple[str, Resultado]]:
        resultados: list[tuple[str, Resultado]] = []
        for bruta in claves:
            clave = (bruta or "").strip()
            resultados.append((clave, await self._cargar_clave(ctx, clave)))
        return resultados

    async def _cargar_clave(self, ctx: ContextoCarga, clave: str) -> Resultado:
        if not reglas.PATRON_CLAVE.fullmatch(clave):
            return Resultado(ERROR, MOTIVO_CLAVE_FORMATO)
        try:
            if await self.repo.clave_existe(ctx.tenant.empresa_id, clave):
                return Resultado(OMITIDO, YaCreada.default_message)
            # La transacción se cierra antes de la llamada al SRI; después se revalida antes de guardar.
            await self.session.commit()
            autorizacion = await self._consultar_sri(clave)
            if autorizacion is None:
                return Resultado(ERROR, MOTIVO_SRI)
            datos = leer_factura(autorizacion.comprobante_xml.strip().encode("utf-8"))
            if await self.repo.clave_existe(ctx.tenant.empresa_id, clave):
                return Resultado(OMITIDO, YaCreada.default_message)
            id_creado = await self.crear_desde_datos(
                ctx,
                datos,
                clave=clave,
                fecha_autorizacion=autorizacion.fecha_autorizacion or datos.fecha_autorizacion_sri,
                job_id=None,
            )
            await self.session.commit()
            return Resultado(CREADO, id=id_creado)
        except ComprobanteRecibidoError as exc:
            await self.session.rollback()
            return Resultado(ERROR, exc.mensaje)
        except Exception:
            await self.session.rollback()
            return Resultado(ERROR, "No se pudo guardar el comprobante")

    async def _consultar_sri(self, clave: str) -> SriAuthorization | None:
        return await consultar_sri_limitado(self.cliente_sri, clave)

    # ---------- reconsulta (HU-09) ----------

    async def reconsultar_xml(self, ctx: ContextoCarga, comprobante_id: int) -> ComprobanteRecibidoModel:
        tenant = ctx.tenant
        comprobante = await self.repo.obtener(tenant.empresa_id, tenant.punto_emision_id, comprobante_id)
        if comprobante is None:
            raise ComprobanteNoEncontrado()
        clave = comprobante.numero_autorizacion
        # Transacción cerrada antes de la llamada al SRI (A1).
        await self.session.commit()
        autorizacion = await self._consultar_sri(clave)
        if autorizacion is None:
            raise SriNoDisponible()
        try:
            datos = leer_factura(autorizacion.comprobante_xml.strip().encode("utf-8"))
        except XmlNoFactura as exc:
            raise SriNoDisponible() from exc
        # Se vuelve a leer con bloqueo de fila antes de guardar (B6).
        comprobante = await self.repo.obtener(tenant.empresa_id, tenant.punto_emision_id, comprobante_id, bloquear=True)
        if comprobante is None:
            raise ComprobanteNoEncontrado()
        if (
            datos.emisor_ruc != comprobante.ruc_emisor
            or not reglas.receptor_corresponde(ctx.ruc_empresa, datos.comprador_identificacion)
            or (datos.clave_acceso or clave) != clave
        ):
            raise XmlNoCorrespondeComprobante()

        anteriores = {"xml": comprobante.xml_contenido is not None}
        comprobante.xml_contenido = autorizacion.comprobante_xml
        if not comprobante.direccion_establecimiento and datos.direccion_establecimiento:
            comprobante.direccion_establecimiento = _recortar(datos.direccion_establecimiento, 500)
        comprobante.actualizado_por = tenant.usuario_id
        comprobante.actualizado_en = ahora_ecuador()

        items = await self.repo.items(comprobante.id)
        if not items:
            for linea in datos.lineas:
                self.repo.agregar(
                    ComprobanteRecibidoItemModel(
                        comprobante_id=comprobante.id,
                        numero_linea=linea.numero_linea,
                        codigo_principal=_recortar(linea.codigo_principal, 50),
                        codigo_auxiliar=_recortar(linea.codigo_auxiliar, 50),
                        descripcion=_recortar(linea.descripcion, 500),
                        cantidad=linea.cantidad,
                        precio_unitario=linea.precio_unitario,
                        descuento=linea.descuento,
                        precio_sin_impuesto=reglas.precio_sin_impuesto(linea.cantidad, linea.precio_unitario, linea.descuento),
                        tarifa_iva=reglas.tarifa_iva(linea.codigo_porcentaje),
                        impuesto=linea.valor_impuesto or Decimal("0"),
                        codigo_impuesto=_recortar(linea.codigo_impuesto, 10),
                        codigo_porcentaje=_recortar(linea.codigo_porcentaje, 4),
                        detalles_adicionales=_detalles_json(linea.detalles_adicionales),
                    )
                )
        else:
            # Los datos existentes no se pierden: solo se completan campos vacíos, emparejando por orden de línea.
            for indice, item in enumerate(items):
                if indice >= len(datos.lineas):
                    break
                linea = datos.lineas[indice]
                if item.codigo_auxiliar is None:
                    item.codigo_auxiliar = _recortar(linea.codigo_auxiliar, 50)
                if item.detalles_adicionales is None and linea.detalles_adicionales:
                    item.detalles_adicionales = _detalles_json(linea.detalles_adicionales)
                if item.codigo_impuesto is None:
                    item.codigo_impuesto = _recortar(linea.codigo_impuesto, 10)
                if item.numero_linea is None:
                    item.numero_linea = linea.numero_linea
                if item.codigo_porcentaje is None:
                    item.codigo_porcentaje = _recortar(linea.codigo_porcentaje, 4)
        await self.repo.flush()
        self._evento(ctx, "RECONSULTAR_XML", comprobante.id, comprobante.numero_autorizacion, anteriores,
                     {"xml": True, "items": len(items) or len(datos.lineas)})
        await self.session.commit()
        return comprobante

# ---------- job TXT ----------

MOTIVO_NO_SOPORTADO = "Tipo de comprobante no soportado"


async def crear_job_txt(session: AsyncSession, ctx: ContextoCarga, nombre: str, data: bytes) -> int:
    """Valida el TXT (422 antes de crear nada), crea el job y sus líneas. Las líneas PENDIENTE las procesa el worker."""
    if len(data) > MAX_TXT_BYTES:
        raise ArchivoSuperaLimite()
    filas = parsear_txt(data)
    tenant = ctx.tenant
    repo = RepositorioComprobantes(session)
    jobs = RepositorioJobs(session)
    job = ComprobanteRecibidoImportJobModel(
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        nombre_archivo=(nombre or "comprobantes.txt")[:255],
        estado="PENDIENTE",
        total_lineas=0,
        cargados=0,
        omitidos=0,
        errores=0,
        creado_por=tenant.usuario_id,
        creado_en=ahora_ecuador(),
        finalizado_en=None,
    )
    jobs.agregar(job)
    await jobs.flush()

    claves_validas = [f.clave_acceso.strip() for f in filas if reglas.PATRON_CLAVE.fullmatch(f.clave_acceso.strip())]
    existentes = await repo.claves_en_empresa(tenant.empresa_id, claves_validas)
    vistas: set[str] = set()
    guardadas = 0
    for fila in filas:
        clave = fila.clave_acceso.strip()
        if not reglas.PATRON_CLAVE.fullmatch(clave):
            continue
        estado, motivo = _clasificar_fila(ctx, fila, clave, vistas, existentes)
        vistas.add(clave)
        guardadas += 1
        jobs.agregar(
            ComprobanteRecibidoImportJobLineaModel(
                job_id=job.id,
                clave_acceso=clave,
                tipo_comprobante=(fila.tipo_comprobante[:50] or None),
                estado=estado,
                motivo=motivo,
                comprobante_id=None,
            )
        )
    job.total_lineas = guardadas
    await jobs.flush()
    await jobs.refrescar_contadores(job)
    await session.commit()
    return job.id


def _clasificar_fila(ctx: ContextoCarga, fila: FilaTxt, clave: str, vistas: set[str], existentes: set[str]) -> tuple[str, str | None]:
    if not reglas.es_factura(fila.tipo_comprobante):
        return "OMITIDO", MOTIVO_NO_SOPORTADO
    if clave in vistas or clave in existentes:
        return "OMITIDO", YaCreada.default_message
    if not reglas.receptor_corresponde(ctx.ruc_empresa, fila.identificacion_receptor):
        return "ERROR", ReceptorNoCorresponde.default_message
    return "PENDIENTE", None
