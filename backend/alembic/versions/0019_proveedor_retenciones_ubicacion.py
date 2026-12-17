"""Retenciones asignadas a proveedor y ubicación (provincia, cantón, parroquia)

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-17
"""

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE proveedores
            ADD COLUMN provincia_codigo VARCHAR(2),
            ADD COLUMN canton_codigo VARCHAR(4),
            ADD COLUMN parroquia_codigo VARCHAR(6);

        CREATE TABLE proveedor_tipos_retencion (
            proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE CASCADE,
            tipo_retencion_id INTEGER NOT NULL REFERENCES tipos_retencion(id),
            PRIMARY KEY (proveedor_id, tipo_retencion_id)
        );

        CREATE INDEX ix_proveedor_tipos_retencion_tipo_retencion_id
            ON proveedor_tipos_retencion (tipo_retencion_id);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS ix_proveedor_tipos_retencion_tipo_retencion_id;
        DROP TABLE IF EXISTS proveedor_tipos_retencion;
        ALTER TABLE proveedores
            DROP COLUMN IF EXISTS parroquia_codigo,
            DROP COLUMN IF EXISTS canton_codigo,
            DROP COLUMN IF EXISTS provincia_codigo;
        """
    )
