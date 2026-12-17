"""Auditoría y borrado lógico en formas de pago

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("formas_pago", sa.Column("creado_por", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True))
    op.add_column("formas_pago", sa.Column("actualizado_por", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True))
    op.add_column("formas_pago", sa.Column("eliminado_por", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True))
    op.add_column(
        "formas_pago",
        sa.Column("eliminado_en", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("formas_pago", "eliminado_en")
    op.drop_column("formas_pago", "eliminado_por")
    op.drop_column("formas_pago", "actualizado_por")
    op.drop_column("formas_pago", "creado_por")
