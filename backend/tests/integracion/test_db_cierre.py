"""Cierre de la transacción de pruebas: orden de cierre de sesiones, savepoints y tolerancia a errores."""

import uuid

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integracion


def _insertar_banco(db, sesion, etiqueta: str, tenant) -> None:
    db.run(
        sesion.execute(
            text(
                "INSERT INTO bancos (empresa_id, punto_emision_id, nombre, activo) VALUES (:e, :p, :n, TRUE)"
            ),
            {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "n": f"BANCO CIERRE {etiqueta} {uuid.uuid4().hex[:8]}"},
        )
    )


def test_dos_sesiones_con_savepoints_se_cierran_en_orden_inverso(db, tenants):
    """s1 confirma (libera su savepoint); s2 queda sin commit. Al cerrar, s2 se revierte y s1 se conserva."""
    s1 = db.sesion()
    s2 = db.sesion()
    _insertar_banco(db, s1, "CONFIRMADO", tenants.a)
    db.run(s1.commit())
    _insertar_banco(db, s2, "PENDIENTE", tenants.a)

    antes = db.fila(
        "SELECT COUNT(*) FROM bancos WHERE punto_emision_id = :p AND nombre LIKE 'BANCO CIERRE %'",
        {"p": tenants.a.punto_emision_id},
    )
    assert antes == 2

    db.cerrar()

    nombres = [fila[0] for fila in db.filas(
        "SELECT nombre FROM bancos WHERE punto_emision_id = :p AND nombre LIKE 'BANCO CIERRE %'",
        {"p": tenants.a.punto_emision_id},
    )]
    assert len(nombres) == 1 and "CONFIRMADO" in nombres[0]
    assert db.sesiones_abiertas == 0


class _SesionQueFallaAlCerrar:
    def __init__(self, nombre: str, registro: list, falla: bool) -> None:
        self.nombre = nombre
        self.registro = registro
        self.falla = falla

    async def close(self) -> None:
        self.registro.append(self.nombre)
        if self.falla:
            raise RuntimeError(f"fallo al cerrar {self.nombre}")


def test_cerrar_intenta_todas_las_sesiones_en_orden_inverso_y_relanza(db):
    """Aunque una sesión falle al cerrar, las demás se cierran (en orden inverso) y el error se relanza."""
    registro: list[str] = []
    contexto = db
    contexto._sesiones.extend(
        [
            _SesionQueFallaAlCerrar("primera", registro, falla=False),
            _SesionQueFallaAlCerrar("segunda", registro, falla=True),
            _SesionQueFallaAlCerrar("tercera", registro, falla=False),
        ]
    )
    with pytest.raises(RuntimeError, match="segunda"):
        contexto.cerrar()
    assert registro == ["tercera", "segunda", "primera"]
    assert contexto.sesiones_abiertas == 0
