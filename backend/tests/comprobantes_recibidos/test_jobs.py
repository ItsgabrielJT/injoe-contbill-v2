"""Job de carga TXT: clasificación de líneas, error del SRI que no detiene el job, reanudación y límite de concurrencia."""

import asyncio

import pytest
from sqlalchemy import text

from app.modules.comprobantes_recibidos.application.carga import crear_job_txt
from app.modules.comprobantes_recibidos.application.dto import ContextoCarga
from app.modules.comprobantes_recibidos.infrastructure import job_runner
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import MAX_IN_FLIGHT
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import SriAuthorization
from app.modules.compras.application.dto import ContextoTenant
from tests.comprobantes_recibidos.conftest import clave_unica, ruc_de_empresa

pytestmark = pytest.mark.integracion

CABECERA = (
    "RUC_EMISOR\tRAZON_SOCIAL_EMISOR\tTIPO_COMPROBANTE\tSERIE_COMPROBANTE\tCLAVE_ACCESO\t"
    "FECHA_AUTORIZACION\tFECHA_EMISION\tIDENTIFICACION_RECEPTOR\tVALOR_SIN_IMPUESTOS\tIVA\t"
    "IMPORTE_TOTAL\tNUMERO_DOCUMENTO_MODIFICADO"
)


def _linea(clave: str, tipo: str = "Factura", receptor: str = "1790012345001") -> str:
    return (
        f"1790011122001\tPROVEEDOR TEST\t{tipo}\t001-001-000000123\t{clave}\t"
        f"15/12/2026 10:00:00\t15/12/2026\t{receptor}\t70.00\t10.50\t80.50\t"
    )


def _txt(*lineas: str) -> bytes:
    return ("\n".join((CABECERA, *lineas)) + "\n").encode("utf-8")


def _contexto(db, tenants) -> ContextoCarga:
    tenant = ContextoTenant(
        empresa_id=tenants.a.empresa_id, punto_emision_id=tenants.a.punto_emision_id, usuario_id=tenants.a.usuario_id
    )
    return ContextoCarga(tenant=tenant, ruc_empresa=ruc_de_empresa(db, tenants.a.empresa_id))


def _lineas(db, job_id: int) -> list[tuple]:
    return db.filas(
        "SELECT clave_acceso, estado, motivo, comprobante_id FROM comprobantes_recibidos_import_job_lineas "
        "WHERE job_id = :j ORDER BY id",
        {"j": job_id},
    )


def _job(db, job_id: int) -> tuple:
    return db.filas(
        "SELECT estado, cargados, omitidos, errores, finalizado_en IS NOT NULL FROM comprobantes_recibidos_import_jobs "
        "WHERE id = :j",
        {"j": job_id},
    )[0]


def test_job_omite_no_factura_duplicados_y_marca_receptor(db, runner, tenants):
    clave = clave_unica()
    contenido = _txt(
        _linea(clave),
        _linea(clave_unica(), tipo="Nota de crédito"),
        _linea(clave),
        _linea(clave_unica(), receptor="1700000000001"),
    )
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "periodo.txt", contenido))

    lineas = _lineas(db, job_id)
    estados = [(estado, motivo) for _, estado, motivo, _ in lineas]
    assert estados == [
        ("PENDIENTE", None),
        ("OMITIDO", "Tipo de comprobante no soportado"),
        ("OMITIDO", "Ya creada"),
        ("ERROR", "Receptor no corresponde a la empresa"),
    ]
    assert _job(db, job_id)[0] == "PENDIENTE"


def test_error_del_sri_en_una_linea_no_detiene_el_job(db, runner, tenants, fake_sri, ejecutor_prueba):
    clave_mala, clave_buena = clave_unica(), clave_unica()
    fake_sri.respuestas[clave_mala] = None
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "periodo.txt", _txt(_linea(clave_mala), _linea(clave_buena))))

    runner.run(ejecutor_prueba._ejecutar(job_id))

    lineas = {clave: (estado, motivo) for clave, estado, motivo, _ in _lineas(db, job_id)}
    assert lineas[clave_mala] == ("ERROR", "No se pudo consultar el SRI")
    assert lineas[clave_buena][0] == "CREADO"
    estado, cargados, omitidos, errores, finalizado = _job(db, job_id)
    assert (estado, cargados, omitidos, errores, finalizado) == ("COMPLETADO", 1, 0, 1, True)


def test_reanudacion_solo_procesa_lineas_pendientes(db, runner, tenants, fake_sri, ejecutor_prueba):
    clave_ya, clave_pendiente = clave_unica(), clave_unica()
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "periodo.txt", _txt(_linea(clave_ya), _linea(clave_pendiente))))
    db.run(db.conexion.execute(
        text(
            "UPDATE comprobantes_recibidos_import_job_lineas SET estado = 'CREADO' WHERE job_id = :j AND clave_acceso = :c"
        ),
        {"j": job_id, "c": clave_ya},
    ))

    runner.run(ejecutor_prueba._ejecutar(job_id))

    assert fake_sri.llamadas == [clave_pendiente]
    estados = {clave: estado for clave, estado, _, _ in _lineas(db, job_id)}
    assert estados[clave_ya] == "CREADO"
    assert estados[clave_pendiente] == "CREADO"


def test_reintentar_fallidos_vuelve_a_consultar_solo_los_errores(db, runner, tenants, fake_sri, ejecutor_prueba):
    clave = clave_unica()
    fake_sri.respuestas[clave] = None
    job_id = runner.run(crear_job_txt(db.sesion(), _contexto(db, tenants), "periodo.txt", _txt(_linea(clave))))
    runner.run(ejecutor_prueba._ejecutar(job_id))
    assert _lineas(db, job_id)[0][1] == "ERROR"

    fake_sri.respuestas.clear()
    fake_sri.llamadas.clear()
    db.run(db.conexion.execute(
        text(
            "UPDATE comprobantes_recibidos_import_job_lineas SET estado = 'PENDIENTE', motivo = NULL WHERE job_id = :j"
        ),
        {"j": job_id},
    ))
    db.run(db.conexion.execute(
        text("UPDATE comprobantes_recibidos_import_jobs SET estado = 'PENDIENTE' WHERE id = :j"),
        {"j": job_id},
    ))
    runner.run(ejecutor_prueba._ejecutar(job_id))

    assert fake_sri.llamadas == [clave]
    assert _lineas(db, job_id)[0][1] == "CREADO"


class _SriLento:
    def __init__(self) -> None:
        self.en_vuelo = 0
        self.maximo = 0

    async def fetch(self, access_key: str) -> SriAuthorization | None:
        self.en_vuelo += 1
        self.maximo = max(self.maximo, self.en_vuelo)
        await asyncio.sleep(0.01)
        self.en_vuelo -= 1
        return None


def test_consultas_al_sri_nunca_pasan_de_cuatro_en_vuelo(runner):
    lento = _SriLento()

    async def ejecutar():
        await asyncio.gather(*(job_runner._consultar_sri(lento, clave_unica()) for _ in range(12)))

    runner.run(ejecutar())
    assert lento.maximo == MAX_IN_FLIGHT
