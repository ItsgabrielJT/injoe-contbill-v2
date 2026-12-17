"""Catálogos de cartera, grupo de proveedor y agente de retención

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op
from sqlalchemy import text

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_dir = Path(__file__).resolve().parents[1].parent / "sql"
    op.execute((sql_dir / "0011_catalogos_cartera.sql").read_text(encoding="utf-8"))
    # Semillas de punto para todos los puntos existentes (punto_id NULL). Misma fuente que la siembra de puntos nuevos.
    semillas = (sql_dir / "catalogos_semillas_punto.sql").read_text(encoding="utf-8")
    op.get_bind().execute(text(semillas), {"punto_id": None})


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS ix_proveedores_grupo_proveedor_id;
        ALTER TABLE proveedores DROP COLUMN IF EXISTS grupo_proveedor_id;
        ALTER TABLE empresas DROP COLUMN IF EXISTS es_agente_retencion;
        DROP TABLE IF EXISTS sustentos_tributarios CASCADE;
        DROP TABLE IF EXISTS tipos_retencion CASCADE;
        DROP TABLE IF EXISTS cuentas_bancarias CASCADE;
        DROP TABLE IF EXISTS bancos CASCADE;
        DROP TABLE IF EXISTS tipos_credito CASCADE;
        DROP TABLE IF EXISTS grupos_proveedor CASCADE;
        """
    )
