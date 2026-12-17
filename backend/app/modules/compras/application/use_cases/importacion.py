"""Casos de uso de importación de comprobantes (XML/RIDE) y homologación de códigos de proveedor."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import CompraEntrada, ContextoTenant, ItemEntrada
from app.modules.compras.application.use_cases.compras import CrearBorradorCompraUseCase
from app.modules.compras.domain import reglas
from app.modules.compras.domain.exceptions import (
    ComprobanteNoCoincide,
    HomologacionNoEncontrada,
    LineasInvalidas,
    NumeroDuplicado,
    ProveedorRequerido,
)
from app.modules.compras.domain.importacion import DatosComprobante, leer_xml, redondear_seis

SIN_SUGERENCIA = {"origen": None, "homologacion_id": None, "producto_id": None, "servicio_id": None, "nombre": None}


@dataclass(frozen=True)
class ProveedorNuevoDatos:
    identificacion: str
    nombres: str
    razon_social: str | None
    tipo_persona: str
    direccion: str | None
    telefono: str | None
    correo: str | None


@dataclass(frozen=True)
class LineaConfirmada:
    codigo_principal: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    recordar_homologacion: bool


@dataclass(frozen=True)
class ConfirmacionImportacion:
    numero_documento: str
    fecha_emision: date
    lineas: list[LineaConfirmada]
    xml_content: str | None = None
    clave_acceso: str | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    proveedor_id: int | None = None
    proveedor_nuevo: ProveedorNuevoDatos | None = None
    bodega_id: int | None = None
    tipo_credito_id: int | None = None
    sustento_tributario_id: int | None = None
    notas: str | None = None


def _verificar_totales(datos: DatosComprobante, cantidades_precios: list[tuple[Decimal, Decimal]], advertencias: list[str]) -> None:
    """Compara el total recalculado (con cantidades y precios ya redondeados) con el importeTotal del XML."""
    if datos.formato != "XML" or not datos.lineas or "total" not in datos.totales:
        return
    if any(linea.tipo_impuesto is None for linea in datos.lineas):
        return
    calculado = reglas.calcular_totales(
        [
            reglas.EntradaLinea(cantidad, precio, linea.descuento_porcentaje, linea.tipo_impuesto)
            for linea, (cantidad, precio) in zip(datos.lineas, cantidades_precios)
        ]
    )
    if calculado.total != datos.totales["total"]:
        advertencias.append(
            f"EL TOTAL CALCULADO ({calculado.total}) NO COINCIDE CON EL DEL COMPROBANTE ({datos.totales['total']})"
        )


class PrevisualizarImportacionUseCase:
    def __init__(self, importacion, compras) -> None:
        self.importacion = importacion
        self.compras = compras

    async def execute(self, datos: DatosComprobante, tenant: ContextoTenant) -> dict:
        advertencias = list(datos.advertencias)
        empresa = await self.compras.datos_empresa(tenant)

        proveedor = None
        if datos.emisor_ruc:
            proveedor = await self.importacion.proveedor_por_identificacion(tenant, datos.emisor_ruc)
        else:
            advertencias.append("NO SE DETECTÓ EL RUC DEL EMISOR")

        if datos.comprador_identificacion is None:
            advertencias.append("NO SE PUDO VERIFICAR EL COMPRADOR (IDENTIFICACIÓN NO DETECTADA)")
        elif datos.comprador_identificacion != empresa.ruc:
            advertencias.append(
                f"EL COMPRADOR {datos.comprador_identificacion} NO COINCIDE CON EL RUC DE LA EMPRESA {empresa.ruc}"
            )
        if datos.numero_documento is None:
            advertencias.append("NÚMERO DE DOCUMENTO NO DETECTADO: ESCRÍBALO ANTES DE CONFIRMAR")
        if datos.fecha_emision is None:
            advertencias.append("FECHA DE EMISIÓN NO DETECTADA: ESCRÍBALA ANTES DE CONFIRMAR")

        proveedor_id = proveedor["id"] if proveedor else None
        if proveedor_id is not None and datos.numero_documento:
            if await self.importacion.compra_duplicada(tenant, proveedor_id, datos.numero_documento):
                raise NumeroDuplicado()

        lineas = []
        cantidades_precios: list[tuple[Decimal, Decimal]] = []
        for indice, linea in enumerate(datos.lineas, start=1):
            cantidad = redondear_seis(linea.cantidad)
            precio = redondear_seis(linea.precio_unitario)
            if cantidad != linea.cantidad:
                advertencias.append(f"LÍNEA {indice}: CANTIDAD {linea.cantidad} REDONDEADA A {cantidad}")
            if precio != linea.precio_unitario:
                advertencias.append(f"LÍNEA {indice}: PRECIO UNITARIO {linea.precio_unitario} REDONDEADO A {precio}")
            cantidades_precios.append((cantidad, precio))
            lineas.append(
                {
                    "indice": indice,
                    "codigo_principal": linea.codigo_principal,
                    "descripcion": linea.descripcion,
                    "cantidad": str(cantidad),
                    "precio_unitario": str(precio),
                    "descuento": str(linea.descuento),
                    "descuento_porcentaje": str(linea.descuento_porcentaje),
                    "subtotal": str(linea.subtotal),
                    "codigo_tarifa": linea.codigo_tarifa,
                    "tipo_impuesto": linea.tipo_impuesto,
                    "sugerencia": await self._sugerir(tenant, proveedor_id, linea.codigo_principal),
                }
            )

        _verificar_totales(datos, cantidades_precios, advertencias)

        proveedor_nuevo = None
        if proveedor is None and datos.emisor_ruc:
            proveedor_nuevo = {
                "identificacion": datos.emisor_ruc,
                "nombres": datos.emisor_razon_social,
                "razon_social": datos.emisor_razon_social,
                "tipo_persona": "PERSONA_JURIDICA" if datos.emisor_ruc[2] in "69" else "PERSONA_NATURAL",
            }
            if datos.emisor_razon_social is None:
                advertencias.append("RAZÓN SOCIAL DEL PROVEEDOR NO DETECTADA: ESCRÍBALA ANTES DE CONFIRMAR")

        return {
            "formato": datos.formato,
            "xml_content": datos.xml_content,
            "clave_acceso": datos.clave_acceso,
            "numero_autorizacion": datos.numero_autorizacion,
            "fecha_autorizacion_sri": datos.fecha_autorizacion_sri,
            "numero_documento": datos.numero_documento,
            "fecha_emision": datos.fecha_emision,
            "emisor": {"ruc": datos.emisor_ruc, "razon_social": datos.emisor_razon_social},
            "comprador_identificacion": datos.comprador_identificacion,
            "proveedor": (
                {"id": proveedor["id"], "identificacion": proveedor["identificacion"],
                 "nombres": proveedor["nombres"], "activo": proveedor["activo"]}
                if proveedor
                else None
            ),
            "proveedor_nuevo": proveedor_nuevo,
            "totales": {clave: str(valor) for clave, valor in datos.totales.items()},
            "lineas": lineas,
            "advertencias": advertencias,
        }

    async def _sugerir(self, tenant: ContextoTenant, proveedor_id: int | None, codigo: str | None) -> dict:
        if not codigo:
            return dict(SIN_SUGERENCIA)
        if proveedor_id is not None:
            homologacion = await self.importacion.homologacion(tenant, proveedor_id, codigo)
            if homologacion:
                return {
                    "origen": "TABLA",
                    "homologacion_id": homologacion["id"],
                    "producto_id": homologacion["producto_id"],
                    "servicio_id": homologacion["servicio_id"],
                    "nombre": homologacion["nombre"],
                }
        producto = await self.importacion.producto_por_codigo(tenant, codigo)
        if producto:
            return {
                "origen": "CODIGO",
                "homologacion_id": None,
                "producto_id": producto["id"],
                "servicio_id": None,
                "nombre": producto["nombre"],
            }
        servicio = await self.importacion.servicio_por_codigo(tenant, codigo)
        if servicio:
            return {
                "origen": "CODIGO",
                "homologacion_id": None,
                "producto_id": None,
                "servicio_id": servicio["id"],
                "nombre": servicio["nombre"],
            }
        return dict(SIN_SUGERENCIA)


class ConfirmarImportacionUseCase:
    """Crea el borrador, guarda el XML y las homologaciones marcadas en UNA transacción."""

    def __init__(
        self,
        importacion,
        compras_atomico,
        reloj,
        session: AsyncSession,
        crear_proveedor: Callable[[ContextoTenant, ProveedorNuevoDatos], Awaitable[int]],
    ) -> None:
        self.importacion = importacion
        self.compras = compras_atomico
        self.reloj = reloj
        self.session = session
        self.crear_proveedor = crear_proveedor

    async def execute(self, datos: ConfirmacionImportacion, tenant: ContextoTenant) -> int:
        numero_autorizacion = datos.numero_autorizacion
        fecha_autorizacion = datos.fecha_autorizacion_sri
        xml_texto = None
        if datos.xml_content:
            xml = leer_xml(datos.xml_content.encode("utf-8"))
            if datos.clave_acceso and xml.clave_acceso and datos.clave_acceso != xml.clave_acceso:
                raise ComprobanteNoCoincide()
            numero_autorizacion = xml.numero_autorizacion
            fecha_autorizacion = xml.fecha_autorizacion_sri
            xml_texto = datos.xml_content

        if (datos.proveedor_id is None) == (datos.proveedor_nuevo is None):
            raise ProveedorRequerido()
        for linea in datos.lineas:
            if linea.recordar_homologacion and not linea.codigo_principal:
                raise LineasInvalidas("PARA RECORDAR LA HOMOLOGACIÓN LA LÍNEA DEBE TENER CÓDIGO DEL PROVEEDOR")

        proveedor_id = datos.proveedor_id
        if proveedor_id is None:
            proveedor_id = await self.crear_proveedor(tenant, datos.proveedor_nuevo)

        items = [
            ItemEntrada(
                producto_id=linea.producto_id,
                servicio_id=linea.servicio_id,
                bodega_id=linea.bodega_id or datos.bodega_id,
                codigo=linea.codigo_principal,
                descripcion=linea.descripcion,
                cantidad=redondear_seis(linea.cantidad),
                precio_unitario=redondear_seis(linea.precio_unitario),
                descuento_porcentaje=linea.descuento_porcentaje,
                tipo_impuesto=linea.tipo_impuesto,
            )
            for linea in datos.lineas
        ]
        entrada = CompraEntrada(
            numero_documento=datos.numero_documento,
            proveedor_id=proveedor_id,
            fecha_emision=datos.fecha_emision,
            items=items,
            tipo_credito_id=datos.tipo_credito_id,
            sustento_tributario_id=datos.sustento_tributario_id,
            bodega_id=datos.bodega_id,
            numero_autorizacion=numero_autorizacion,
            fecha_autorizacion_sri=fecha_autorizacion,
            notas=datos.notas,
        )
        creada = await CrearBorradorCompraUseCase(self.compras, self.reloj).execute(entrada, tenant)
        if xml_texto is not None:
            await self.importacion.fijar_xml(tenant, creada.id, xml_texto)
        for linea in datos.lineas:
            if linea.recordar_homologacion:
                await self.importacion.guardar_homologacion(
                    tenant, proveedor_id, linea.codigo_principal, linea.producto_id, linea.servicio_id
                )
        await self.session.commit()
        return creada.id


class ListarHomologacionesUseCase:
    def __init__(self, importacion) -> None:
        self.importacion = importacion

    async def execute(self, tenant: ContextoTenant, proveedor_id: int | None) -> list[dict]:
        return await self.importacion.listar_homologaciones(tenant, proveedor_id)


class EliminarHomologacionUseCase:
    def __init__(self, importacion, session: AsyncSession) -> None:
        self.importacion = importacion
        self.session = session

    async def execute(self, tenant: ContextoTenant, homologacion_id: int) -> None:
        if not await self.importacion.eliminar_homologacion(tenant, homologacion_id):
            raise HomologacionNoEncontrada()
        await self.session.commit()
