"""Fixtures de comprobantes recibidos: SRI simulado, ejecutor de jobs sobre la transacción de la prueba y datos de factura.

Todo corre dentro de la transacción revertida de las fixtures `db`, `tenants` y `cliente` (ver tests/conftest.py).
El SRI nunca se consulta de verdad: se sustituye por FakeSri.

Cada factura de prueba usa un RUC emisor único y su clave de acceso recalculada (dígito verificador módulo 11),
para no chocar con los proveedores y homologaciones que ya existen en la base local.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.infrastructure import job_runner
from app.modules.comprobantes_recibidos.infrastructure.job_runner import EjecutorJobs
from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import SriAuthorization
from app.modules.comprobantes_recibidos.presentation.api import router as router_comprobantes
from app.modules.comprobantes_recibidos.presentation.api.cuota import reiniciar_cuotas

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sri"
XML_FACTURA_TEXTO = (FIXTURES / "factura_v110.xml").read_text(encoding="utf-8")
CLAVE_FIXTURE = "1512202601179001112200110010010000001231234567810"
RUC_FIXTURE = "1790011122001"
RUC_RECEPTOR_EMPRESA = "1790012345001"  # RUC de la empresa de pruebas (tenant A, injoedev)


def ruc_unico() -> str:
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


def _digito_verificador(base: str) -> int:
    total = 0
    for indice, digito in enumerate(reversed(base)):
        total += int(digito) * (2 + indice % 6)
    resultado = 11 - total % 11
    if resultado == 11:
        return 0
    if resultado == 10:
        return 1
    return resultado


def clave_para_ruc(ruc: str) -> str:
    """Clave válida (DV módulo 11) de la factura de la fixture, con otro RUC emisor."""
    base = CLAVE_FIXTURE[:10] + ruc + CLAVE_FIXTURE[23:48]
    return base + str(_digito_verificador(base))


def clave_con_secuencial(ruc: str, secuencial: str) -> str:
    """Clave válida de la fixture con otro RUC emisor y otro secuencial (posiciones 30 a 38)."""
    base = CLAVE_FIXTURE[:10] + ruc + CLAVE_FIXTURE[23:30] + secuencial + CLAVE_FIXTURE[39:48]
    return base + str(_digito_verificador(base))


def factura_para_ruc(ruc: str) -> str:
    """XML de la fixture con RUC emisor y clave de acceso propios."""
    return XML_FACTURA_TEXTO.replace(CLAVE_FIXTURE, clave_para_ruc(ruc)).replace(RUC_FIXTURE, ruc)


def clave_unica() -> str:
    """Clave de 49 dígitos sin validar DV: válida para el flujo TXT/SRI (no para la carga XML)."""
    return str(uuid.uuid4().int % 10**49).zfill(49)


@dataclass
class FakeSri:
    """Sustituye al cliente del SRI. Por defecto devuelve una factura del RUC emisor indicado."""

    ruc: str = field(default_factory=ruc_unico)
    respuestas: dict[str, str | None] = field(default_factory=dict)
    llamadas: list[str] = field(default_factory=list)

    async def fetch(self, access_key: str) -> SriAuthorization | None:
        self.llamadas.append(access_key)
        if access_key in self.respuestas:
            xml = self.respuestas[access_key]
        else:
            # Por defecto el SRI autoriza la factura del RUC emisor que lleva la propia clave (así coincide con la subida).
            ruc = access_key[10:23] if len(access_key) == 49 and access_key.isdigit() else self.ruc
            xml = factura_para_ruc(ruc)
        if xml is None:
            return None
        return SriAuthorization(comprobante_xml=xml, numero_autorizacion=access_key, fecha_autorizacion=None)


def _fabrica_sesiones(db):
    """Sesiones de la app para el ejecutor: comparten la transacción de la prueba (SAVEPOINT)."""

    def fabrica():
        return AsyncSession(bind=db.conexion, join_transaction_mode="create_savepoint", expire_on_commit=False)

    return fabrica


@pytest.fixture
def fake_sri() -> FakeSri:
    return FakeSri()


@pytest.fixture
def ejecutor_prueba(db, runner, fake_sri, monkeypatch):
    """Ejecutor de jobs con SRI simulado. Los carriles van en serie: la conexión de prueba no admite operaciones paralelas."""
    monkeypatch.setattr(job_runner, "CARRILES_POR_JOB", 1)
    ejecutor = EjecutorJobs(_fabrica_sesiones(db), fake_sri)
    # Las pruebas de API no lanzan el job en segundo plano (compartiría la conexión de la prueba):
    # se registra el job y las pruebas de jobs lo ejecutan con ejecutor._ejecutar(job_id).
    ejecutor.iniciados = []
    ejecutor.iniciar = lambda job_id, empresa_id: ejecutor.iniciados.append((job_id, empresa_id))
    monkeypatch.setattr(job_runner, "_ejecutor", ejecutor)
    monkeypatch.setattr(router_comprobantes, "obtener_ejecutor", lambda: ejecutor)
    monkeypatch.setattr(router_comprobantes, "_cliente_sri", lambda: fake_sri)
    yield ejecutor
    runner.run(ejecutor.cerrar())


@pytest.fixture(autouse=True)
def sri_prueba(fake_sri, monkeypatch):
    """Sustituye el SRI de las rutas de carga en todas las pruebas del módulo: nunca hay red."""
    monkeypatch.setattr(router_comprobantes, "_cliente_sri", lambda: fake_sri)
    return fake_sri


def ruc_de_empresa(db, empresa_id: int) -> str:
    return db.fila("SELECT ruc FROM empresas WHERE id = :e", {"e": empresa_id})


def categoria_de_empresa(db, empresa_id: int, punto_id: int) -> int:
    return db.fila(
        "SELECT id FROM categorias_producto WHERE empresa_id = :e AND punto_emision_id = :p ORDER BY id LIMIT 1",
        {"e": empresa_id, "p": punto_id},
    )


def producto_de_empresa(db, empresa_id: int, punto_id: int) -> int:
    return db.fila(
        "SELECT id FROM productos WHERE empresa_id = :e AND punto_emision_id = :p AND activo ORDER BY id LIMIT 1",
        {"e": empresa_id, "p": punto_id},
    )


def servicio_de_empresa(db, empresa_id: int, punto_id: int) -> int:
    return db.fila(
        "SELECT id FROM servicios WHERE empresa_id = :e AND punto_emision_id = :p AND activo ORDER BY id LIMIT 1",
        {"e": empresa_id, "p": punto_id},
    )


def subir_xml(cliente, contenido: bytes, nombre: str = "factura.xml"):
    """Carga un XML por el endpoint real. Devuelve la respuesta HTTP."""
    return cliente._runner.run(
        cliente._cliente.post(
            cliente._ruta("/comprobantes-recibidos/importar/xml"),
            files=[("files", (nombre, contenido, "text/xml"))],
            headers=cliente._cabeceras(None),
        )
    )


def subir_txt(cliente, nombre: str, contenido: bytes):
    """Sube un archivo al endpoint de TXT por multipart. Devuelve la respuesta HTTP."""
    return cliente._runner.run(
        cliente._cliente.post(
            cliente._ruta("/comprobantes-recibidos/importar/txt"),
            files={"file": (nombre, contenido, "text/plain")},
            headers=cliente._cabeceras(None),
        )
    )


def cargar_factura(cliente, ruc: str | None = None) -> tuple[int, str]:
    """Crea un comprobante desde la factura de prueba (RUC propio). Devuelve (id, clave de acceso)."""
    ruc = ruc or ruc_unico()
    respuesta = subir_xml(cliente, factura_para_ruc(ruc).encode("utf-8"))
    assert respuesta.status_code == 201, respuesta.text
    resultado = respuesta.json()["resultados"][0]
    assert resultado["estado"] == "CREADO", resultado
    return resultado["id"], clave_para_ruc(ruc)


@pytest.fixture(autouse=True)
def cuotas_limpias():
    """Cada prueba empieza con la cuota de solicitudes en cero (el límite vive en memoria del proceso)."""
    reiniciar_cuotas()
    yield
    reiniciar_cuotas()
