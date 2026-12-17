"""Casos de uso de cobros a clientes: crear, anular, listados, exportación, detalle y auditoría.

Crear y anular son una sola transacción: cualquier error revierte todo (cuotas, formas y cabecera).
"""

from __future__ import annotations

from dataclasses import replace

from app.modules.cobros.application.dto import CobroEntrada, ContextoTenant, FiltrosCobros
from app.modules.cobros.application.ports.repositorios import CobrosRepositorio, CuentasPorCobrarPort, RelojPort
from app.modules.cobros.application.views import (
    AnulacionCobro,
    AuditoriaCobro,
    CobroCreado,
    CobroFila,
    CuotaAplicada,
    DatosExportacionCobros,
    DetalleCobro,
    ListadoCobros,
)
from app.modules.cobros.domain import exceptions as errores
from app.modules.cobros.domain import reglas
from app.shared.application.paginacion import Pagina, normalizar_busqueda
from app.shared.application.trazabilidad import OrigenDocumento, descripcion
from app.shared.domain import reparto
from app.shared.domain.dinero import CERO, formatear, redondear

MAX_FILAS_EXPORTACION = 5000
TIPOS_DOCUMENTO = {"FAC": "FACTURA"}


def _texto_documentos(cuotas: list, info: dict) -> str:
    """Documentos afectados, sin repetir: 'FACTURA 001-001-000000001 | ...'."""
    vistos: list[str] = []
    for cuota_id, _monto in cuotas:
        c = info.get(cuota_id)
        if c is None:
            continue
        linea = f"{TIPOS_DOCUMENTO.get(c.tipo_documento, c.tipo_documento)} {c.numero_documento or ''}".strip()
        if linea not in vistos:
            vistos.append(linea)
    return " | ".join(vistos)


async def _filas(repo: CobrosRepositorio, cxc: CuentasPorCobrarPort, tenant: ContextoTenant, base: list[dict]) -> list[CobroFila]:
    if not base:
        return []
    ids = [r["id"] for r in base]
    formas = await repo.formas_de_cobros(tenant, ids)
    cuotas = await repo.cuotas_de_cobros(tenant, ids)
    todas = sorted({cid for pares in cuotas.values() for cid, _ in pares})
    info = {c.id: c for c in await cxc.consultar(tenant, todas)} if todas else {}
    filas: list[CobroFila] = []
    for r in base:
        texto_formas = " | ".join(
            f"{f.forma_nombre} {f.numero_documento} {formatear(f.monto, '$')}" for f in formas.get(r["id"], [])
        )
        filas.append(
            CobroFila(
                id=r["id"],
                numero=r["numero"],
                cliente_id=r["cliente_id"],
                cliente_nombre=r["cliente_nombre"],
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


class CrearCobroUseCase:
    def __init__(self, repo: CobrosRepositorio, cxc: CuentasPorCobrarPort, reloj: RelojPort) -> None:
        self._repo = repo
        self._cxc = cxc
        self._reloj = reloj

    async def execute(self, entrada: CobroEntrada, tenant: ContextoTenant) -> CobroCreado:
        total = redondear(entrada.total)
        if total <= CERO:
            raise errores.CobroTotalInvalido()
        if not entrada.formas:
            raise errores.CobroFormasRequeridas()
        if not entrada.cuotas_ids:
            raise errores.CobroCuotasRequeridas()
        ids = list(entrada.cuotas_ids)
        if len(set(ids)) != len(ids):
            raise errores.CobroCuotaRepetida()
        if not reglas.fecha_permitida(entrada.fecha, self._reloj.hoy()):
            raise errores.CobroFechaFutura()
        if not await self._repo.cliente_existe(tenant, entrada.cliente_id):
            raise errores.CobroClienteNoEncontrado()

        cuotas = await self._cxc.bloquear(tenant, ids)  # FOR UPDATE; 404 si alguna no es del tenant
        for c in cuotas:
            if c.cliente_id != entrada.cliente_id:
                raise errores.CobroCuotaNoDelCliente()
            if c.estado == "ANULADA" or c.saldo <= CERO:
                raise errores.CobroCuotaSinSaldo(c.numero_cuota)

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
            raise errores.CobroExcedeSaldo(str(exc.total_pago), str(exc.saldo_seleccionado)) from exc
        except reparto.CuotaNoCubierta as exc:
            raise errores.CobroCuotaNoCubierta(exc.numero) from exc

        ahora = self._reloj.ahora()
        numero = await self._repo.siguiente_numero(tenant)
        try:
            cobro_id = await self._repo.insertar_cobro(
                tenant,
                numero=numero,
                cliente_id=entrada.cliente_id,
                fecha=entrada.fecha,
                descripcion=reglas.texto(entrada.descripcion),
                total=total,
                ahora=ahora,
            )
            await self._repo.insertar_cuotas(tenant, cobro_id, [(a.cuota_id, a.aplicado) for a in asignaciones])
            formas = [
                (forma_id, cuenta, documento or reglas.documento_efectivo(cobro_id), monto)
                for forma_id, cuenta, documento, monto in filas_formas
            ]
            await self._repo.insertar_formas(tenant, cobro_id, formas, ahora)
            await self._cxc.abonar(tenant, [(a.cuota_id, a.aplicado) for a in asignaciones])
            await self._repo.confirmar()
        except Exception:
            await self._repo.revertir()
            raise
        return CobroCreado(id=cobro_id, numero=numero, total=total, estado=reglas.ESTADO_PROCESADO)

    async def _validar_formas(self, tenant: ContextoTenant, entrada: CobroEntrada, total) -> list[tuple]:
        formas = entrada.formas
        if sum((redondear(f.monto) for f in formas), CERO) != total:
            raise errores.CobroFormasNoCuadran()
        codigos = await self._repo.formas_validas(tenant, [f.forma_pago_id for f in formas])
        pedidas = list({f.cuenta_bancaria_id for f in formas if f.cuenta_bancaria_id is not None})
        cuentas_ok = await self._repo.cuentas_validas(tenant, pedidas) if pedidas else set()
        filas: list[tuple] = []
        documentos: list[str] = []
        for f in formas:
            codigo = codigos.get(f.forma_pago_id)
            if codigo is None:
                raise errores.CobroFormaNoAplicable()
            cuenta = None
            if reglas.requiere_cuenta_bancaria(codigo):
                if f.cuenta_bancaria_id is None:
                    raise errores.CobroCuentaRequerida()
                if f.cuenta_bancaria_id not in cuentas_ok:
                    raise errores.CobroCuentaNoEncontrada()
                cuenta = f.cuenta_bancaria_id
            documento = reglas.texto(f.numero_documento)
            if documento is None and reglas.requiere_numero_documento(codigo):
                raise errores.CobroDocumentoRequerido()
            if documento is not None:
                if documento in documentos:
                    raise errores.CobroDocumentoRepetido(documento)
                documentos.append(documento)
            filas.append((f.forma_pago_id, cuenta, documento, redondear(f.monto)))
        if documentos:
            ocupados = await self._repo.documentos_ocupados(tenant, documentos)
            for documento in documentos:
                if documento in ocupados:
                    raise errores.CobroDocumentoDuplicado(documento)
        return filas


class AnularCobroUseCase:
    def __init__(self, repo: CobrosRepositorio, cxc: CuentasPorCobrarPort, reloj: RelojPort) -> None:
        self._repo = repo
        self._cxc = cxc
        self._reloj = reloj

    async def execute(self, cobro_id: int, motivo: str | None, tenant: ContextoTenant) -> None:
        texto = (motivo or "").strip().upper()
        if not texto:
            raise errores.CobroMotivoRequerido()
        cobro = await self._repo.bloquear_cobro(tenant, cobro_id)
        if cobro is None:
            raise errores.CobroNoEncontrado()
        if not reglas.puede_anular(cobro.estado):
            raise errores.CobroNoAnulable()
        asignaciones = await self._repo.cuotas_del_cobro(tenant, cobro_id)
        try:
            await self._cxc.devolver(tenant, asignaciones)
            await self._repo.marcar_anulado(tenant, cobro_id, texto, self._reloj.ahora())
            await self._repo.confirmar()
        except Exception:
            await self._repo.revertir()
            raise


class ListarCobrosUseCase:
    def __init__(self, repo: CobrosRepositorio, cxc: CuentasPorCobrarPort) -> None:
        self._repo = repo
        self._cxc = cxc

    async def execute(self, filtros: FiltrosCobros, tenant: ContextoTenant) -> ListadoCobros:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        total, base = await self._repo.listar_base(tenant, normalizados, normalizados.pagina, normalizados.tamanio)
        filas = await _filas(self._repo, self._cxc, tenant, base)
        totales = await self._repo.totales(tenant, normalizados)
        return ListadoCobros(
            pagina=Pagina(elementos=filas, total=total, pagina=normalizados.pagina, tamanio=normalizados.tamanio),
            totales=totales,
        )


class ExportarCobrosUseCase:
    def __init__(self, repo: CobrosRepositorio, cxc: CuentasPorCobrarPort) -> None:
        self._repo = repo
        self._cxc = cxc

    async def execute(self, filtros: FiltrosCobros, tenant: ContextoTenant) -> DatosExportacionCobros:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        total, base = await self._repo.todas_base(tenant, normalizados, MAX_FILAS_EXPORTACION + 1)
        if total > MAX_FILAS_EXPORTACION:
            raise errores.CobroExportacionExcedeLimite(MAX_FILAS_EXPORTACION)
        filas = await _filas(self._repo, self._cxc, tenant, base)
        totales = await self._repo.totales(tenant, normalizados)
        empresa, ruc, _direccion, ruta_logo = await self._repo.datos_empresa(tenant)
        usuario = await self._repo.nombre_usuario(tenant.usuario_id)
        return DatosExportacionCobros(
            filas=filas, totales=totales, empresa=empresa, ruc=ruc, ruta_logo=ruta_logo, usuario=usuario
        )


class ObtenerCobroUseCase:
    def __init__(self, repo: CobrosRepositorio, cxc: CuentasPorCobrarPort) -> None:
        self._repo = repo
        self._cxc = cxc

    async def execute(self, cobro_id: int, tenant: ContextoTenant) -> DetalleCobro:
        base = await self._repo.detalle_base(tenant, cobro_id)
        if base is None:
            raise errores.CobroNoEncontrado()
        formas = (await self._repo.formas_de_cobros(tenant, [cobro_id])).get(cobro_id, [])
        pares = (await self._repo.cuotas_de_cobros(tenant, [cobro_id])).get(cobro_id, [])
        info = {c.id: c for c in await self._cxc.consultar(tenant, [cid for cid, _ in pares])} if pares else {}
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
            tipo="COBRO A CLIENTE",
            id=cobro_id,
            numero=f"{base['numero']:09d}",
            fecha=base["fecha"],
            tercero_nombre=base["cliente_nombre"],
            etiqueta_tercero="CLIENTE",
            usuario_nombre=base["procesado_por"],
        )
        trazabilidad = [descripcion(origen)]
        anulacion = None
        if base["estado"] == reglas.ESTADO_ANULADO:
            trazabilidad.append(
                descripcion(
                    OrigenDocumento(
                        tipo="REVERSO POR ANULACIÓN DE COBRO",
                        id=cobro_id,
                        numero=f"{base['numero']:09d}",
                        fecha=base["anulado_en"],
                        tercero_nombre=base["cliente_nombre"],
                        etiqueta_tercero="CLIENTE",
                        usuario_nombre=base["anulado_por"],
                        motivo=base["motivo_anulacion"],
                    )
                )
            )
            anulacion = AnulacionCobro(
                motivo=base["motivo_anulacion"] or "", usuario=base["anulado_por"], fecha=base["anulado_en"]
            )
        return DetalleCobro(
            id=base["id"],
            numero=base["numero"],
            cliente_id=base["cliente_id"],
            cliente_nombre=base["cliente_nombre"],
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
            auditoria=AuditoriaCobro(
                creado_por=base["creado_por"],
                creado_en=base["creado_en"],
                actualizado_por=base["actualizado_por"],
                actualizado_en=base["actualizado_en"],
                eliminado_por=base["eliminado_por"],
                eliminado_en=base["eliminado_en"],
            ),
        )


class ListarAuditoriaCobrosUseCase:
    def __init__(self, repo: CobrosRepositorio) -> None:
        self._repo = repo

    async def execute(self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None):
        return await self._repo.auditoria(tenant, pagina, tamanio, normalizar_busqueda(busqueda))


class CuotasPendientesUseCase:
    def __init__(self, cxc: CuentasPorCobrarPort) -> None:
        self._cxc = cxc

    async def execute(self, tenant: ContextoTenant, cliente_id: int) -> list:
        return await self._cxc.pendientes(tenant, cliente_id)


__all__ = [
    "AnularCobroUseCase",
    "CrearCobroUseCase",
    "CuotasPendientesUseCase",
    "ExportarCobrosUseCase",
    "ListarAuditoriaCobrosUseCase",
    "ListarCobrosUseCase",
    "ObtenerCobroUseCase",
]
