"""Fixtures de integración contra la base local (contbill_db).

Todo lo que una prueba escribe queda dentro de UNA transacción externa que se revierte al terminar:
- las sesiones de la app y de la prueba usan SAVEPOINT (join_transaction_mode="create_savepoint"),
  así que sus commit() no confirman nada de verdad;
- al final se hace rollback de la transacción externa: no queda ninguna fila.

Las pruebas son síncronas: un asyncio.Runner de sesión ejecuta las corrutinas (no hace falta pytest-asyncio).

Fixtures principales:
- runner: ejecutor de corrutinas (`runner.run(coro)`).
- db: conexión con transacción revertida. db.sesion() devuelve un AsyncSession dentro de esa transacción.
- tenants: dataclass con el tenant A (empresa injoedev, usuario admin) y un tenant B aislado (empresa y punto propios).
- cliente: cliente HTTP (ASGITransport) con métodos get/post/put/patch/delete síncronos.
  Por defecto autenticado como tenant A; `cliente.sin_token()` o `cliente.con(tenants.b)` cambian la identidad.
- marcador "integracion": `pytest -m integracion` o `pytest -m "not integracion"`.
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, create_async_engine

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.config import settings  # noqa: E402
from app.core.database import get_db_session  # noqa: E402
from app.core.security import crear_access_token  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "integracion: prueba contra la base local con transacción revertida")


@pytest.fixture(scope="session")
def runner():
    with asyncio.Runner() as ejecutor:
        yield ejecutor


@dataclass
class Tenant:
    empresa_id: int
    punto_emision_id: int
    usuario_id: int
    nombre_usuario: str
    token: str = field(repr=False)

    @property
    def cabeceras(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@dataclass
class Tenants:
    a: Tenant
    b: Tenant


class Db:
    """Conexión dentro de la transacción de la prueba. Las llamadas se ejecutan con runner.run()."""

    def __init__(self, runner: asyncio.Runner, conexion: AsyncConnection) -> None:
        self._runner = runner
        self.conexion = conexion
        self._sesiones: list[AsyncSession] = []

    def run(self, corrutina):
        return self._runner.run(corrutina)

    def sesion(self) -> AsyncSession:
        """Sesión que comparte la transacción de la prueba. Sus commit() no confirman nada real."""
        sesion = AsyncSession(bind=self.conexion, join_transaction_mode="create_savepoint", expire_on_commit=False)
        self._sesiones.append(sesion)
        return sesion

    def fila(self, sql: str, parametros: dict[str, Any] | None = None) -> Any:
        return self.run(self.conexion.execute(text(sql), parametros or {})).scalar_one()

    def filas(self, sql: str, parametros: dict[str, Any] | None = None) -> list[tuple]:
        return [tuple(r) for r in self.run(self.conexion.execute(text(sql), parametros or {})).all()]

    @property
    def sesiones_abiertas(self) -> int:
        return len(self._sesiones)

    def cerrar(self) -> None:
        """Cierra las sesiones en orden inverso de creación. Intenta cerrar todas aunque una falle y relanza el primer error."""
        errores: list[BaseException] = []
        for sesion in reversed(self._sesiones):
            try:
                self._runner.run(sesion.close())
            except Exception as exc:  # se sigue con las demás; el error se relanza al final
                errores.append(exc)
        self._sesiones.clear()
        if errores:
            raise errores[0]


async def _conectar(engine):
    return await engine.connect()


async def _abrir_transaccion(conexion):
    return await conexion.begin()


# Límites de la sesión de pruebas: una prueba rota no puede dejar la base bloqueada indefinidamente.
LIMITES_SESION = (
    "SET lock_timeout = '10s'",
    "SET idle_in_transaction_session_timeout = '60s'",
    "SET statement_timeout = '60s'",
)


async def _aplicar_limites(conexion):
    for sentencia in LIMITES_SESION:
        await conexion.execute(text(sentencia))


@pytest.fixture
def db(runner):
    """Transacción externa revertida al final de cada prueba."""
    engine = create_async_engine(settings.async_database_url)
    conexion = runner.run(_conectar(engine))
    transaccion = runner.run(_abrir_transaccion(conexion))
    contexto = Db(runner, conexion)
    try:
        runner.run(_aplicar_limites(conexion))
        yield contexto
    finally:
        # La transacción externa se revierte SIEMPRE, aunque falle el cierre de una sesión o la conexión.
        try:
            contexto.cerrar()
        finally:
            try:
                runner.run(transaccion.rollback())
            finally:
                try:
                    runner.run(conexion.close())
                finally:
                    runner.run(engine.dispose())


def _identificadores_tenant_b() -> tuple[str, str]:
    """Slug y RUC únicos por ejecución: dos corridas simultáneas no chocan en los índices únicos de empresas."""
    slug = f"empresa-b-{uuid.uuid4().hex[:12]}"
    ruc = "9" + str(uuid.uuid4().int % 10**12).zfill(12)
    return slug, ruc


def _crear_tenant_b(db: Db) -> tuple[int, int]:
    slug, ruc = _identificadores_tenant_b()
    empresa = db.fila(
        "INSERT INTO empresas (nombre, slug, ruc, direccion) "
        "VALUES ('EMPRESA B TEST', :slug, :ruc, 'DIRECCION B') RETURNING id",
        {"slug": slug, "ruc": ruc},
    )
    punto = db.fila(
        "INSERT INTO puntos_emision (empresa_id, punto_emision, codigo, direccion, factura_seq, nota_credito_seq, "
        "nota_debito_seq, retencion_seq, liquidacion_compra_seq, guia_remision_seq) "
        "VALUES (:e, '001', '002', 'PUNTO B', 0, 0, 0, 0, 0, 0) RETURNING id",
        {"e": empresa},
    )
    return empresa, punto


@pytest.fixture
def tenants(db) -> Tenants:
    """Tenant A: primera empresa y punto de la base (usuario admin). Tenant B: empresa y punto nuevos."""
    empresa_a, punto_a = db.filas("SELECT empresa_id, id FROM puntos_emision ORDER BY id LIMIT 1")[0]
    nombre_admin = db.fila("SELECT nombre_completo FROM usuarios WHERE id = 1")
    empresa_b, punto_b = _crear_tenant_b(db)
    a = Tenant(
        empresa_id=empresa_a,
        punto_emision_id=punto_a,
        usuario_id=1,
        nombre_usuario=nombre_admin,
        token=crear_access_token({"sub": "1", "empresa_id": empresa_a, "punto_emision_id": punto_a, "type": "access"}),
    )
    b = Tenant(
        empresa_id=empresa_b,
        punto_emision_id=punto_b,
        usuario_id=1,
        nombre_usuario=nombre_admin,
        token=crear_access_token({"sub": "1", "empresa_id": empresa_b, "punto_emision_id": punto_b, "type": "access"}),
    )
    return Tenants(a=a, b=b)


class ClienteHttp:
    """Cliente HTTP síncrono sobre la app (ASGITransport). Por defecto autenticado como tenant A."""

    def __init__(self, runner: asyncio.Runner, cliente: httpx.AsyncClient, tenant: Tenant | None) -> None:
        self._runner = runner
        self._cliente = cliente
        self._tenant = tenant

    def con(self, tenant: Tenant | None) -> "ClienteHttp":
        return ClienteHttp(self._runner, self._cliente, tenant)

    def sin_token(self) -> "ClienteHttp":
        return self.con(None)

    def _cabeceras(self, cabeceras: dict[str, str] | None) -> dict[str, str]:
        base = dict(self._tenant.cabeceras) if self._tenant else {}
        base.update(cabeceras or {})
        return base

    def _ruta(self, ruta: str) -> str:
        return ruta if ruta.startswith("/api/") else f"{API}{ruta}"

    def request(
        self,
        metodo: str,
        ruta: str,
        *,
        json: Any = None,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        return self._runner.run(
            self._cliente.request(
                metodo, self._ruta(ruta), json=json, headers=self._cabeceras(headers), params=params
            )
        )

    def get(self, ruta: str, **kwargs) -> httpx.Response:
        return self.request("GET", ruta, **kwargs)

    def post(self, ruta: str, **kwargs) -> httpx.Response:
        return self.request("POST", ruta, **kwargs)

    def put(self, ruta: str, **kwargs) -> httpx.Response:
        return self.request("PUT", ruta, **kwargs)

    def patch(self, ruta: str, **kwargs) -> httpx.Response:
        return self.request("PATCH", ruta, **kwargs)

    def delete(self, ruta: str, **kwargs) -> httpx.Response:
        return self.request("DELETE", ruta, **kwargs)


@pytest.fixture
def cliente(runner, db, tenants) -> ClienteHttp:
    """Cliente HTTP autenticado como tenants.a. Las dependencias de BD usan la transacción de la prueba."""

    async def sesion_de_prueba():
        sesion = AsyncSession(bind=db.conexion, join_transaction_mode="create_savepoint", expire_on_commit=False)
        try:
            yield sesion
        finally:
            await sesion.close()

    app.dependency_overrides[get_db_session] = sesion_de_prueba
    transporte = httpx.ASGITransport(app=app)
    cliente_async = httpx.AsyncClient(transport=transporte, base_url="http://test")
    runner.run(cliente_async.__aenter__())
    try:
        yield ClienteHttp(runner, cliente_async, tenants.a)
    finally:
        runner.run(cliente_async.__aexit__(None, None, None))
        app.dependency_overrides.pop(get_db_session, None)
