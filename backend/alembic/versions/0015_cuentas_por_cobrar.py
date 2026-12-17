"""Cuentas por cobrar, tipo de crédito y trazabilidad de factura

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0015_cuentas_por_cobrar.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS ix_facturas_tipo_credito_id;
        ALTER TABLE facturas
            DROP COLUMN IF EXISTS anulado_por,
            DROP COLUMN IF EXISTS anulado_en,
            DROP COLUMN IF EXISTS motivo_anulacion,
            DROP COLUMN IF EXISTS error_inventario,
            DROP COLUMN IF EXISTS error_cuentas_cobrar,
            DROP COLUMN IF EXISTS cuentas_cobrar_generadas_en,
            DROP COLUMN IF EXISTS tipo_credito_id;
        DROP TABLE IF EXISTS cuentas_por_cobrar_cambios;
        DROP TABLE IF EXISTS cuentas_por_cobrar;
        """
    )
