"""Cobros a clientes (cabecera, cuotas afectadas y formas)

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0016_cobros.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS cobros_formas;
        DROP TABLE IF EXISTS cobros_cuotas;
        DROP TABLE IF EXISTS cobros;
        """
    )
