"""Pagos a proveedores (cabecera, cuotas afectadas y formas)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0014_pagos.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS pagos_formas;
        DROP TABLE IF EXISTS pagos_cuotas;
        DROP TABLE IF EXISTS pagos;
        """
    )
