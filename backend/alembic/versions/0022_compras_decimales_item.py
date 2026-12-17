"""Cantidad y precio unitario de ítems de compra con 6 decimales

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "compras_items",
        "cantidad",
        existing_type=sa.Numeric(12, 2),
        type_=sa.Numeric(18, 6),
        existing_nullable=False,
    )
    op.alter_column(
        "compras_items",
        "precio_unitario",
        existing_type=sa.Numeric(14, 2),
        type_=sa.Numeric(18, 6),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "compras_items",
        "cantidad",
        existing_type=sa.Numeric(18, 6),
        type_=sa.Numeric(12, 2),
        existing_nullable=False,
    )
    op.alter_column(
        "compras_items",
        "precio_unitario",
        existing_type=sa.Numeric(18, 6),
        type_=sa.Numeric(14, 2),
        existing_nullable=False,
    )
