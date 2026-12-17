"""Notas de crédito de proveedor (cabecera, ítems, cuotas, aplicaciones y reasignaciones)

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0018_notas_credito_proveedor.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS notas_credito_proveedor_reasignaciones;
        DROP TABLE IF EXISTS notas_credito_proveedor_aplicaciones;
        DROP TABLE IF EXISTS notas_credito_proveedor_cuotas;
        DROP TABLE IF EXISTS notas_credito_proveedor_items;
        DROP TABLE IF EXISTS notas_credito_proveedor;
        """
    )
