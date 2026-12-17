"""Casos de uso de pagos a proveedores: crear, anular, listados, exportación, detalle y auditoría.

Crear y anular son una sola transacción: cualquier error revierte todo (cuotas, formas y cabecera).
"""

from __future__ import annotations

from dataclasses import replace

from app.modules.pagos.application.dto import ContextoTenant, FiltrosPagos, PagoEntrada
from app.modules.pagos.application.ports.repositorios import CuentasPorPagarPort, PagosRepositorio, RelojPort
from app.modules.pagos.application.views import (
    AnulacionPago,
    AuditoriaPago,
    CuotaAplicada,
    DatosExportacionPagos,
    DetallePago,
    ListadoPagos,
    PagoCreado,
    PagoFila,
)
from app.modules.pagos.domain import exceptions as errores
from app.modules.pagos.domain import reglas
from app.shared.application.paginacion import Pagina, normalizar_busqueda
from app.shared.application.trazabilidad import OrigenDocumento, descripcion
from app.shared.domain import reparto
from app.shared.domain.dinero import CERO, formatear, redondear

MAX_FILAS_EXPORTACION = 5000
TIPOS_DOCUMENTO = {"COM": "COMPRA", "NVC": "NOTA DE VENTA"}


def _texto_documentos(cuotas: list, info: dict) -> str:
    """Documentos afectados, sin repetir: 'COMPRA 001-001-000000001 | ...'."""
    vistos: list[str] = []
    for cuota_id, _monto in cuotas:
        c = info.get(cuota_id)
        if c is None:
            continue
        linea = f"{TIPOS_DOCUMENTO.get(c.tipo_documento, c.tipo_documento)} {c.numero_documento or ''}".strip()
        if linea not in vistos:
            vistos.append(linea)
    return " | ".join(vistos)


async def _filas(repo: PagosRepositorio, cxp: CuentasPorPagarPort, tenant: ContextoTenant, base: list[dict]) -> list[PagoFila]:
    if not base:
        return []
    ids = [r["id"] for r in base]
    formas = await repo.formas_de_pagos(tenant, ids)
    cuotas = await repo.cuotas_de_pagos(tenant, ids)
    todas = sorted({cid for pares in cuotas.values() for cid, _ in pares})
    info = {c.id: c for c in await cxp.consultar(tenant, todas)} if todas else {}
    filas: list[PagoFila] = []
    for r in base:
        texto_formas = " | ".join(
            f"{f.forma_nombre} {f.numero_documento} {formatear(f.monto, '$')}" for f in formas.get(r["id"], [])
        )
        filas.append(
            PagoFila(
                id=r["id"],
                numero=r["numero"],
                proveedor_id=r["proveedor_id"],
                proveedor_nombre=r["proveedor_nombre"],
                identificacion=r["identificacion"],
                correo=r["correo"],
                fecha=r["fecha"],
                estado=r["estado"],
                descripcion=r["descripcion"],
                total=r["total"],
                documentos=_texto_documentos(cuotas.get(r["id"], []), info),
                formas=texto_formas,
                creado_por=r["creado_por"],
                procesado_por=r["procesado_por"],
                creado_en=r["creado_en"],
                procesado_en=r["procesado_en"],
            )
        )
    return filas


class CrearPagoUseCase:
    def __init__(self, repo: PagosRepositorio, cxp: CuentasPorPagarPort, reloj: RelojPort) -> None:
        self._repo = repo
        self._cxp = cxp
        self._reloj = reloj

    async def execute(self, entrada: PagoEntrada, tenant: ContextoTenant) -> PagoCreado:
        total = redondear(entrada.total)
        if total <= CERO:
            raise errores.PagoTotalInvalido()
        if not entrada.formas:
            raise errores.PagoFormasRequeridas()
        if not entrada.cuotas_ids:
            raise errores.PagoCuotasRequeridas()
        ids = list(entrada.cuotas_ids)
        if len(set(ids)) != len(ids):
            raise errores.PagoCuotaRepetida()
        if not reglas.fecha_permitida(entrada.fecha, self._reloj.hoy()):
            raise errores.PagoFechaFutura()
        if not await self._repo.proveedor_existe(tenant, entrada.proveedor_id):
            raise errores.PagoProveedorNoEncontrado()

        cuotas = await self._cxp.bloquear(tenant, ids)  # FOR UPDATE; 404 si alguna no es del tenant
        for c in cuotas:
            if c.proveedor_id != entrada.proveedor_id:
                raise errores.PagoCuotaNoDelProveedor()
            if c.estado == "ANULADA" or c.saldo <= CERO:
                raise errores.PagoCuotaSinSaldo(c.numero_cuota)

        filas_formas = await self._validar_formas(tenant, entrada, total)

        try:
            asignaciones = reparto.repartir(
                total,
                [
                    reparto.SaldoCuota(id=c.id, numero=c.numero_cuota, fecha_vencimiento=c.fecha_vencimiento, saldo=c.saldo)
                    for c in cuotas
                ],
            )
        except reparto.PagoExcedeSaldo as exc:
            raise errores.PagoExcedeSaldo(str(exc.total_pago), str(exc.saldo_seleccionado)) from exc
        except reparto.CuotaNoCubierta as exc:
            raise errores.PagoCuotaNoCubierta(exc.numero) from exc

        ahora = self._reloj.ahora()
        numero = await self._repo.siguiente_numero(tenant)
        try:
            pago_id = await self._repo.insertar_pago(
                tenant,
                numero=numero,
                proveedor_id=entrada.proveedor_id,
                fecha=entrada.fecha,
                descripcion=reglas.texto(entrada.descripcion),
                total=total,
                ahora=ahora,
            )
            await self._repo.insertar_cuotas(tenant, pago_id, [(a.cuota_id, a.aplicado) for a in asignaciones])
            formas = [
                (forma_id, cuenta, documento or reglas.documento_efectivo(pago_id), monto)
                for forma_id, cuenta, documento, monto in filas_formas
            ]
            await self._repo.insertar_formas(tenant, pago_id, formas, ahora)
            await self._cxp.abonar(tenant, [(a.cuota_id, a.aplicado) for a in asignaciones])
            await self._repo.confirmar()
        except Exception:
            await self._repo.revertir()
            raise
        return PagoCreado(id=pago_id, numero=numero, total=total, estado=reglas.ESTADO_PROCESADO)

    async def _validar_formas(self, tenant: ContextoTenant, entrada: PagoEntrada, total) -> list[tuple]:
        formas = entrada.formas
        if sum((redondear(f.monto) for f in formas), CERO) != total:
            raise errores.PagoFormasNoCuadran()
        codigos = await self._repo.formas_validas(tenant, [f.forma_pago_id for f in formas])
        pedidas = list({f.cuenta_bancaria_id for f in formas if f.cuenta_bancaria_id is not None})
        cuentas_ok = await self._repo.cuentas_validas(tenant, pedidas) if pedidas else set()
        filas: list[tuple] = []
        documentos: list[str] = []
        for f in formas:
            codigo = codigos.get(f.forma_pago_id)
            if codigo is None:
                raise errores.PagoFormaNoAplicable()
            cuenta = None
            if reglas.requiere_cuenta_bancaria(codigo):
                if f.cuenta_bancaria_id is None:
                    raise errores.PagoCuentaRequerida()
                if f.cuenta_bancaria_id not in cuentas_ok:
                    raise errores.PagoCuentaNoEncontrada()
                cuenta = f.cuenta_bancaria_id
            documento = reglas.texto(f.numero_documento)
            if documento is None and reglas.requiere_numero_documento(codigo):
                raise errores.PagoDocumentoRequerido()
            if documento is not None:
                if documento in documentos:
                    raise errores.PagoDocumentoRepetido(documento)
                documentos.append(documento)
            filas.append((f.forma_pago_id, cuenta, documento, redondear(f.monto)))
        if documentos:
            ocupados = await self._repo.documentos_ocupados(tenant, documentos)
            for documento in documentos:
                if documento in ocupados:
                    raise errores.PagoDocumentoDuplicado(documento)
        return filas


class AnularPagoUseCase:
    def __init__(self, repo: PagosRepositorio, cxp: CuentasPorPagarPort, reloj: RelojPort) -> None:
        self._repo = repo
        self._cxp = cxp
        self._reloj = reloj

    async def execute(self, pago_id: int, motivo: str | None, tenant: ContextoTenant) -> None:
        texto = (motivo or "").strip().upper()
        if not texto:
            raise errores.PagoMotivoRequerido()
        pago = await self._repo.bloquear_pago(tenant, pago_id)
        if pago is None:
            raise errores.PagoNoEncontrado()
        if not reglas.puede_anular(pago.estado):
            raise errores.PagoNoAnulable()
        asignaciones = await self._repo.cuotas_del_pago(tenant, pago_id)
        try:
            await self._cxp.devolver(tenant, asignaciones)
            await self._repo.marcar_anulado(tenant, pago_id, texto, self._reloj.ahora())
            await self._repo.confirmar()
        except Exception:
            await self._repo.revertir()
            raise


class ListarPagosUseCase:
    def __init__(self, repo: PagosRepositorio, cxp: CuentasPorPagarPort) -> None:
        self._repo = repo
        self._cxp = cxp

    async def execute(self, filtros: FiltrosPagos, tenant: ContextoTenant) -> ListadoPagos:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        total, base = await self._repo.listar_base(tenant, normalizados, normalizados.pagina, normalizados.tamanio)
        filas = await _filas(self._repo, self._cxp, tenant, base)
        totales = await self._repo.totales(tenant, normalizados)
        return ListadoPagos(
            pagina=Pagina(elementos=filas, total=total, pagina=normalizados.pagina, tamanio=normalizados.tamanio),
            totales=totales,
        )


class ExportarPagosUseCase:
    def __init__(self, repo: PagosRepositorio, cxp: CuentasPorPagarPort) -> None:
        self._repo = repo
        self._cxp = cxp

    async def execute(self, filtros: FiltrosPagos, tenant: ContextoTenant) -> DatosExportacionPagos:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        total, base = await self._repo.todas_base(tenant, normalizados, MAX_FILAS_EXPORTACION + 1)
        if total > MAX_FILAS_EXPORTACION:
            raise errores.PagoExportacionExcedeLimite(MAX_FILAS_EXPORTACION)
        filas = await _filas(self._repo, self._cxp, tenant, base)
        totales = await self._repo.totales(tenant, normalizados)
        empresa, ruc, _direccion, ruta_logo = await self._repo.datos_empresa(tenant)
        usuario = await self._repo.nombre_usuario(tenant.usuario_id)
        return DatosExportacionPagos(
            filas=filas, totales=totales, empresa=empresa, ruc=ruc, ruta_logo=ruta_logo, usuario=usuario
        )


class ObtenerPagoUseCase:
    def __init__(self, repo: PagosRepositorio, cxp: CuentasPorPagarPort) -> None:
        self._repo = repo
        self._cxp = cxp

    async def execute(self, pago_id: int, tenant: ContextoTenant) -> DetallePago:
        base = await self._repo.detalle_base(tenant, pago_id)
        if base is None:
            raise errores.PagoNoEncontrado()
        formas = (await self._repo.formas_de_pagos(tenant, [pago_id])).get(pago_id, [])
        pares = (await self._repo.cuotas_de_pagos(tenant, [pago_id])).get(pago_id, [])
        info = {c.id: c for c in await self._cxp.consultar(tenant, [cid for cid, _ in pares])} if pares else {}
        cuotas = [
            CuotaAplicada(
                cuota_id=cid,
                tipo_documento=info[cid].tipo_documento,
                documento_id=info[cid].documento_id,
                numero_documento=info[cid].numero_documento,
                numero_cuota=info[cid].numero_cuota,
                fecha_vencimiento=info[cid].fecha_vencimiento,
                monto=monto,
            )
            for cid, monto in pares
            if cid in info
        ]
        origen = OrigenDocumento(
            tipo="PAGO A PROVEEDOR",
            id=pago_id,
            numero=f"{base['numero']:09d}",
            fecha=base["fecha"],
            tercero_nombre=base["proveedor_nombre"],
            etiqueta_tercero="PROVEEDOR",
            usuario_nombre=base["procesado_por"],
        )
        trazabilidad = [descripcion(origen)]
        anulacion = None
        if base["estado"] == reglas.ESTADO_ANULADO:
            trazabilidad.append(
                descripcion(
                    OrigenDocumento(
                        tipo="REVERSO POR ANULACIÓN DE PAGO",
                        id=pago_id,
                        numero=f"{base['numero']:09d}",
                        fecha=base["anulado_en"],
                        tercero_nombre=base["proveedor_nombre"],
                        etiqueta_tercero="PROVEEDOR",
                        usuario_nombre=base["anulado_por"],
                        motivo=base["motivo_anulacion"],
                    )
                )
            )
            anulacion = AnulacionPago(
                motivo=base["motivo_anulacion"] or "", usuario=base["anulado_por"], fecha=base["anulado_en"]
            )
        return DetallePago(
            id=base["id"],
            numero=base["numero"],
            proveedor_id=base["proveedor_id"],
            proveedor_nombre=base["proveedor_nombre"],
            identificacion=base["identificacion"],
            fecha=base["fecha"],
            descripcion=base["descripcion"],
            estado=base["estado"],
            total=base["total"],
            procesado_en=base["procesado_en"],
            procesado_por=base["procesado_por"],
            anulacion=anulacion,
            formas=formas,
            cuotas=cuotas,
            trazabilidad=trazabilidad,
            auditoria=AuditoriaPago(
                creado_por=base["creado_por"],
                creado_en=base["creado_en"],
                actualizado_por=base["actualizado_por"],
                actualizado_en=base["actualizado_en"],
                eliminado_por=base["eliminado_por"],
                eliminado_en=base["eliminado_en"],
            ),
        )


class ListarAuditoriaPagosUseCase:
    def __init__(self, repo: PagosRepositorio) -> None:
        self._repo = repo

    async def execute(self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None):
        return await self._repo.auditoria(tenant, pagina, tamanio, normalizar_busqueda(busqueda))


class CuotasPendientesUseCase:
    def __init__(self, cxp: CuentasPorPagarPort) -> None:
        self._cxp = cxp

    async def execute(self, tenant: ContextoTenant, proveedor_id: int) -> list:
        return await self._cxp.pendientes(tenant, proveedor_id)


__all__ = [
    "AnularPagoUseCase",
    "CrearPagoUseCase",
    "CuotasPendientesUseCase",
    "ExportarPagosUseCase",
    "ListarAuditoriaPagosUseCase",
    "ListarPagosUseCase",
    "ObtenerPagoUseCase",
]
