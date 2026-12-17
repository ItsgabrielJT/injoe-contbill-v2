"""Notas de venta en compras (cabecera e ítems) y FK de cuentas por pagar

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0017_notas_venta_compra.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS uq_cuentas_por_pagar_nota_cuota;
        ALTER TABLE cuentas_por_pagar DROP CONSTRAINT IF EXISTS fk_cuentas_por_pagar_nota_venta_compra;
        DROP TABLE IF EXISTS notas_venta_compra_items;
        DROP TABLE IF EXISTS notas_venta_compra;
        """
    )
