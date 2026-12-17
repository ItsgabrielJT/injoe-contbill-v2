"""Retención en cuentas por pagar (se resta del saldo)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0013_cxp_retencion.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE cuentas_por_pagar DROP CONSTRAINT IF EXISTS ck_cuentas_por_pagar_saldo;
        ALTER TABLE cuentas_por_pagar DROP CONSTRAINT IF EXISTS ck_cuentas_por_pagar_retencion;
        ALTER TABLE cuentas_por_pagar DROP COLUMN IF EXISTS retencion;
        ALTER TABLE cuentas_por_pagar
            ADD CONSTRAINT ck_cuentas_por_pagar_saldo CHECK (saldo BETWEEN 0 AND monto);
        """
    )
