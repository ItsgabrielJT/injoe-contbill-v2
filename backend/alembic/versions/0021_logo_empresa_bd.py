"""Logo de empresa en BD (empresas.logo BYTEA) con backfill desde archivos existentes

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

from app.core.config import settings
from app.modules.configuracion.infrastructure.logo_storage import validar_y_normalizar_logo

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

MAX_BYTES_LOGO = 5 * 1024 * 1024


def _leer_logo_archivo(ruta_logo: str) -> bytes | None:
    """Lee el logo solo si está dentro de la carpeta de storage, existe y no excede 5 MB."""
    base = settings.logo_storage_path.parent.resolve()
    archivo = (settings.logo_storage_path.parent / ruta_logo.strip()).resolve()
    if not archivo.is_relative_to(base) or not archivo.is_file():
        return None
    if archivo.stat().st_size > MAX_BYTES_LOGO:
        return None
    return archivo.read_bytes() or None


def upgrade() -> None:
    op.add_column("empresas", sa.Column("logo", sa.LargeBinary(), nullable=True))

    bind = op.get_bind()
    filas = bind.execute(
        sa.text("SELECT id, ruta_logo FROM empresas WHERE ruta_logo IS NOT NULL AND btrim(ruta_logo) <> ''")
    ).fetchall()
    actualizar = sa.text("UPDATE empresas SET logo = :logo WHERE id = :id").bindparams(
        sa.bindparam("logo", type_=sa.LargeBinary)
    )
    for empresa_id, ruta_logo in filas:
        contenido = _leer_logo_archivo(ruta_logo)
        if contenido is None:
            continue
        try:
            normalizado = validar_y_normalizar_logo(contenido, "logo.png", "image/png")
        except ValueError:
            continue
        bind.execute(actualizar, {"logo": normalizado, "id": empresa_id})


def downgrade() -> None:
    op.drop_column("empresas", "logo")
