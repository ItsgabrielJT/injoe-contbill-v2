"""Pruebas de seguridad de comprobantes recibidos: límites de tamaño, rate limit, XXE, aislamiento por empresa y punto,
claim de líneas, transacción cerrada durante la consulta al SRI, cierre de job ante fallo y escape de LIKE."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import crear_access_token
from app.modules.comprobantes_recibidos.application.carga import CasoCarga, crear_job_txt
from app.modules.comprobantes_recibidos.application.dto import ContextoCarga
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio_jobs import RepositorioJobs
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import (
    MAX_RESPUESTA_BYTES,
    SriAuthorizationClient,
)
from app.modules.compras.application.dto import ContextoTenant
from tests.comprobantes_recibidos.conftest import (
    FakeSri,
    cargar_factura,
    clave_para_ruc,
    clave_unica,
    factura_para_ruc,
    ruc_de_empresa,
    ruc_unico,
    subir_txt,
    subir_xml,
)

pytestmark = pytest.mark.integracion

RUTA = "/comprobantes-recibidos"
CABECERA = (
    "RUC_EMISOR\tRAZON_SOCIAL_EMISOR\tTIPO_COMPROBANTE\tSERIE_COMPROBANTE\tCLAVE_ACCESO\t"
    "FECHA_AUTORIZACION\tFECHA_EMISION\tIDENTIFICACION_RECEPTOR\tVALOR_SIN_IMPUESTOS\tIVA\t"
    "IMPORTE_TOTAL\tNUMERO_DOCUMENTO_MODIFICADO"
)


def _linea_txt(clave: str) -> str:
    return (
        f"1790011122001\tPROVEEDOR TEST\tFactura\t001-001-000000123\t{clave}\t"
        "15/12/2026 10:00:00\t15/12/2026\t1790012345001\t70.00\t10.50\t80.50\t"
    )


def _contexto(db, tenants) -> ContextoCarga:
    tenant = ContextoTenant(
        empresa_id=tenants.a.empresa_id, punto_emision_id=tenants.a.punto_emision_id, usuario_id=tenants.a.usuario_id
    )
    return ContextoCarga(tenant=tenant, ruc_empresa=ruc_de_empresa(db, tenants.a.empresa_id))


# ---------- límites de tamaño ----------


def test_txt_mayor_a_2_1_mb_responde_413(cliente):
    contenido = CABECERA.encode() + b"\n" + b"x" * (int(2.2 * 1024 * 1024))
    respuesta = subir_txt(cliente, "grande.txt", contenido)
    assert respuesta.status_code == 413


def test_body_en_streaming_sin_content_length_se_corta_con_413(cliente):
    async def fragmentos():
        for _ in range(3):
            yield b"{" + b"a" * (1200 * 1024)

    respuesta = cliente._runner.run(
        cliente._cliente.post(
            cliente._ruta(RUTA + "/homologaciones/lote"),
            content=fragmentos(),
            headers={**cliente._cabeceras(None), "Content-Type": "application/json"},
        )
    )
    assert respuesta.status_code == 413


def test_otras_rutas_del_modulo_tienen_limite_de_1_mb(cliente):
    cuerpo = {"items": [], "relleno": "x" * (1100 * 1024)}
    respuesta = cliente.post(RUTA + "/homologaciones/lote", json=cuerpo)
    assert respuesta.status_code == 413


def test_limite_no_afecta_a_otros_modulos(cliente):
    respuesta = cliente._runner.run(cliente._cliente.get("/salud"))
    assert respuesta.status_code == 200


def test_txt_con_mas_de_5000_lineas_responde_422(cliente):
    lineas = [CABECERA] + [_linea_txt(clave_unica()) for _ in range(5001)]
    respuesta = subir_txt(cliente, "muchas.txt", ("\n".join(lineas) + "\n").encode("utf-8"))
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == "El archivo supera el máximo de 5000 líneas de comprobantes"


# ---------- rate limit ----------


def test_rate_limit_responde_429_tras_20_solicitudes_por_minuto(cliente):
    cuerpo = {"claves_acceso": ["123"]}
    for _ in range(20):
        assert cliente.post(RUTA + "/importar/clave-acceso", json=cuerpo).status_code == 201
    respuesta = cliente.post(RUTA + "/importar/clave-acceso", json=cuerpo)
    assert respuesta.status_code == 429
    assert respuesta.json()["detail"] == "Demasiadas solicitudes, intente más tarde"


# ---------- XXE y carga ----------


def test_xml_con_entidad_externa_queda_error_en_201(cliente):
    xxe = (
        b'<?xml version="1.0"?><!DOCTYPE factura [<!ENTITY ext SYSTEM "file:///etc/passwd">]>'
        b"<factura>&ext;</factura>"
    )
    respuesta = subir_xml(cliente, xxe)
    assert respuesta.status_code == 201
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "ERROR"
    assert resultado["motivo"] == "El XML no es una factura válida"


def test_detalles_adicionales_se_acotan_a_20_elementos_y_300_caracteres(cliente, fake_sri):
    ruc = ruc_unico()
    detalles = "".join(f'<detAdicional nombre="N{i}" valor="{"v" * 400}"/>' for i in range(25))
    xml = factura_para_ruc(ruc).replace("<impuestos>", f"<detallesAdicionales>{detalles}</detallesAdicionales><impuestos>", 1)
    # El SRI autoriza el mismo contenido: la carga guarda la versión autorizada (con los detalles).
    fake_sri.respuestas[clave_para_ruc(ruc)] = xml
    respuesta = subir_xml(cliente, xml.encode("utf-8"))
    comprobante_id = respuesta.json()["resultados"][0]["id"]
    assert comprobante_id is not None, respuesta.text

    item = cliente.get(f"{RUTA}/{comprobante_id}").json()["items"][0]
    assert len(item["detalles_adicionales"]) == 20
    assert all(len(d["valor"]) == 300 for d in item["detalles_adicionales"])


# ---------- aislamiento por empresa y punto ----------


def _token_de_punto(empresa_id: int, punto_id: int) -> SimpleNamespace:
    token = crear_access_token({"sub": "1", "empresa_id": empresa_id, "punto_emision_id": punto_id, "type": "access"})
    return SimpleNamespace(cabeceras={"Authorization": f"Bearer {token}"})


def test_otra_empresa_y_otro_punto_responden_404(cliente, db, tenants):
    comprobante_id, _ = cargar_factura(cliente)
    otro_punto = db.fila(
        "INSERT INTO puntos_emision (empresa_id, punto_emision, codigo, direccion, factura_seq, nota_credito_seq, "
        "nota_debito_seq, retencion_seq, liquidacion_compra_seq, guia_remision_seq) "
        "VALUES (:e, '002', '003', 'PUNTO 2', 0, 0, 0, 0, 0, 0) RETURNING id",
        {"e": tenants.a.empresa_id},
    )
    del_otro_punto = cliente.con(_token_de_punto(tenants.a.empresa_id, otro_punto))

    assert del_otro_punto.get(f"{RUTA}/{comprobante_id}").status_code == 404
    assert del_otro_punto.get(RUTA + "/").json()["total"] == 0
    assert del_otro_punto.delete(f"{RUTA}/{comprobante_id}").status_code == 404
    assert cliente.con(tenants.b).get(f"{RUTA}/{comprobante_id}").status_code == 404


# ---------- LIKE escapado ----------


def test_busqueda_libre_escapa_comodines_de_like(cliente):
    cargar_factura(cliente)
    assert cliente.get(RUTA + "/", params={"q": "%"}).json()["total"] == 0
    assert cliente.get(RUTA + "/", params={"q": "_"}).json()["total"] == 0
    assert cliente.get(RUTA + "/", params={"q": "PROVEEDOR"}).json()["total"] == 0
    assert cliente.get(RUTA + "/", params={"q": "001-001"}).json()["total"] == 1


# ---------- jobs: claim, cierre ante fallo ----------


def test_claim_impide_que_dos_procesos_tomen_la_misma_linea(db, runner, tenants, fake_sri, ejecutor_prueba):
    clave = clave_unica()
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "p.txt", (CABECERA + "\n" + _linea_txt(clave) + "\n").encode()))
    linea_id = db.fila("SELECT id FROM comprobantes_recibidos_import_job_lineas WHERE job_id = :j", {"j": job_id})
    db.run(db.conexion.execute(
        text("UPDATE comprobantes_recibidos_import_job_lineas SET en_proceso_desde = now() WHERE id = :i"),
        {"i": linea_id},
    ))

    runner.run(ejecutor_prueba._procesar_linea(job_id, linea_id, _contexto(db, tenants)))

    assert fake_sri.llamadas == []
    assert db.fila("SELECT estado FROM comprobantes_recibidos_import_job_lineas WHERE id = :i", {"i": linea_id}) == "PENDIENTE"


def test_linea_ya_resuelta_no_se_vuelve_a_procesar(db, runner, tenants, fake_sri, ejecutor_prueba):
    clave = clave_unica()
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "p.txt", (CABECERA + "\n" + _linea_txt(clave) + "\n").encode()))
    linea_id = db.fila("SELECT id FROM comprobantes_recibidos_import_job_lineas WHERE job_id = :j", {"j": job_id})
    ctx = _contexto(db, tenants)

    runner.run(ejecutor_prueba._procesar_linea(job_id, linea_id, ctx))
    runner.run(ejecutor_prueba._procesar_linea(job_id, linea_id, ctx))

    assert fake_sri.llamadas == [clave]
    assert db.fila("SELECT estado FROM comprobantes_recibidos_import_job_lineas WHERE id = :i", {"i": linea_id}) == "CREADO"


def test_job_que_falla_de_forma_no_controlada_se_cierra(db, runner, tenants, ejecutor_prueba, monkeypatch):
    job_id = runner.run(crear_job_txt(
        db.sesion(), _contexto(db, tenants), "p.txt", (CABECERA + "\n" + _linea_txt(clave_unica()) + "\n").encode()
    ))

    def fallo(self, job_id):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(RepositorioJobs, "lineas_pendientes", fallo)
    runner.run(ejecutor_prueba._ejecutar(job_id))

    estado_linea = db.fila("SELECT estado FROM comprobantes_recibidos_import_job_lineas WHERE job_id = :j", {"j": job_id})
    motivo = db.fila("SELECT motivo FROM comprobantes_recibidos_import_job_lineas WHERE job_id = :j", {"j": job_id})
    estado_job = db.fila("SELECT estado FROM comprobantes_recibidos_import_jobs WHERE id = :j", {"j": job_id})
    assert estado_linea == "ERROR"
    assert motivo == "Error inesperado al procesar el job"
    assert estado_job == "COMPLETADO"


# ---------- transacción cerrada durante la consulta al SRI ----------


class _SriObservador(FakeSri):
    """Registra si la sesión de la app tenía una transacción abierta en el momento de la consulta al SRI."""

    def __init__(self, sesion: AsyncSession) -> None:
        super().__init__()
        self.sesion = sesion
        self.en_transaccion: list[bool] = []

    async def fetch(self, access_key: str):
        self.en_transaccion.append(self.sesion.in_transaction())
        return await super().fetch(access_key)


def test_la_transaccion_se_cierra_antes_de_consultar_el_sri_al_cargar_xml(db, runner, tenants):
    sesion = db.sesion()
    observador = _SriObservador(sesion)
    caso = CasoCarga(sesion, observador)
    ruc = ruc_unico()

    resultado = runner.run(caso.cargar_xml(_contexto(db, tenants), "f.xml", factura_para_ruc(ruc).encode("utf-8")))

    assert resultado.estado == "CREADO"
    assert observador.en_transaccion == [False]


def test_la_transaccion_se_cierra_antes_de_consultar_el_sri_al_reconsultar(db, runner, tenants):
    ruc = ruc_unico()
    sesion = db.sesion()
    observador = _SriObservador(sesion)
    caso = CasoCarga(sesion, observador)
    ctx = _contexto(db, tenants)
    resultado = runner.run(caso.cargar_xml(ctx, "f.xml", factura_para_ruc(ruc).encode("utf-8")))
    observador.en_transaccion.clear()

    runner.run(caso.reconsultar_xml(ctx, resultado.id))

    assert observador.en_transaccion == [False]


def test_la_transaccion_se_cierra_antes_de_consultar_el_sri_al_cargar_clave(db, runner, tenants):
    sesion = db.sesion()
    observador = _SriObservador(sesion)
    caso = CasoCarga(sesion, observador)

    resultados = runner.run(caso.cargar_claves(_contexto(db, tenants), [clave_unica()]))

    assert resultados[0][1].estado == "CREADO"
    assert observador.en_transaccion == [False]


# ---------- cliente del SRI: respuesta acotada ----------


def test_respuesta_del_sri_mayor_a_5_mb_se_descarta():
    async def cuerpo():
        for _ in range(7):
            yield b"a" * (1024 * 1024)

    def manejador(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=cuerpo())

    cliente = SriAuthorizationClient("https://sri.test/ws", transport=httpx.MockTransport(manejador))
    assert MAX_RESPUESTA_BYTES == 5 * 1024 * 1024
    assert asyncio.run(cliente.fetch("1" * 49)) is None


# ---------- re-auditoría: N1, N3, N4 ----------


def test_reintentar_cuenta_en_la_cuota_y_responde_429(cliente):
    for _ in range(20):
        assert cliente.post(RUTA + "/jobs-importacion/999999/reintentar-fallidos").status_code == 404
    respuesta = cliente.post(RUTA + "/jobs-importacion/999999/reintentar-fallidos")
    assert respuesta.status_code == 429


def test_cuota_purga_las_claves_vencidas(monkeypatch):
    from types import SimpleNamespace

    from app.modules.comprobantes_recibidos.presentation.api import cuota

    reloj = [0.0]
    monkeypatch.setattr(cuota, "time", SimpleNamespace(monotonic=lambda: reloj[0]))
    cuota.reiniciar_cuotas()
    cuota.verificar_cuota(1, 1, "importar_txt")
    reloj[0] = 100.0
    cuota.verificar_cuota(2, 2, "importar_xml")

    assert (1, 1, "importar_txt") not in cuota._registros
    assert (2, 2, "importar_xml") in cuota._registros
    cuota.reiniciar_cuotas()


def test_un_carril_fallido_cancela_los_demas_antes_de_cerrar(db, runner, tenants, ejecutor_prueba, monkeypatch):
    import asyncio

    from app.modules.comprobantes_recibidos.infrastructure import job_runner

    job_id = runner.run(crear_job_txt(
        db.sesion(), _contexto(db, tenants), "p.txt",
        (CABECERA + "\n" + "\n".join(_linea_txt(clave_unica()) for _ in range(3)) + "\n").encode(),
    ))
    monkeypatch.setattr(job_runner, "CARRILES_POR_JOB", 3)
    lineas = [r[0] for r in db.filas("SELECT id FROM comprobantes_recibidos_import_job_lineas WHERE job_id = :j ORDER BY id", {"j": job_id})]
    canceladas: list[int] = []

    async def procesar(job, linea_id, ctx):
        if linea_id == lineas[0]:
            raise RuntimeError("carril fallido")
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            canceladas.append(linea_id)
            raise

    monkeypatch.setattr(ejecutor_prueba, "_procesar_linea", procesar)
    with pytest.raises(RuntimeError, match="carril fallido"):
        runner.run(ejecutor_prueba._ejecutar_job(job_id))

    assert sorted(canceladas) == sorted(lineas[1:])
