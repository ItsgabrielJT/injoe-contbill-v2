"""Compras, cuentas por pagar y origen de movimientos de inventario

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-16
"""

from pathlib import Path

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0012_compras_cuentas_por_pagar.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS cuentas_por_pagar_cambios CASCADE;
        DROP TABLE IF EXISTS cuentas_por_pagar CASCADE;
        DROP TABLE IF EXISTS codigos_producto_proveedor CASCADE;
        DROP TABLE IF EXISTS compras_retenciones CASCADE;
        DROP TABLE IF EXISTS compras_items CASCADE;
        DROP TABLE IF EXISTS compras CASCADE;
        DROP TYPE IF EXISTS estado_cuota;
        DROP TYPE IF EXISTS estado_documento_compra;
        DROP INDEX IF EXISTS uq_movimientos_inventario_reversado;
        DROP INDEX IF EXISTS ix_movimientos_inventario_origen;
        ALTER TABLE movimientos_inventario
            DROP COLUMN IF EXISTS movimiento_reversado_id,
            DROP COLUMN IF EXISTS motivo,
            DROP COLUMN IF EXISTS usuario_id,
            DROP COLUMN IF EXISTS tercero_identificacion,
            DROP COLUMN IF EXISTS tercero_nombre,
            DROP COLUMN IF EXISTS origen_fecha,
            DROP COLUMN IF EXISTS origen_numero,
            DROP COLUMN IF EXISTS origen_id,
            DROP COLUMN IF EXISTS origen_tipo;
        """
    )
