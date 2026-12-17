"""Comprobantes recibidos: cabeceras, ítems, jobs de carga TXT, líneas de job y auditoría

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-17
"""

from pathlib import Path

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_path = Path(__file__).resolve().parents[1].parent / "sql" / "0020_comprobantes_recibidos.sql"
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    # Orden inverso a la creación. La cabecera va antes que los jobs porque referencia al job que la cargó.
    op.execute(
        """
        DROP TABLE IF EXISTS comprobantes_recibidos_eventos CASCADE;
        DROP TABLE IF EXISTS comprobantes_recibidos_import_job_lineas CASCADE;
        DROP TABLE IF EXISTS comprobantes_recibidos_items CASCADE;
        DROP TABLE IF EXISTS comprobantes_recibidos CASCADE;
        DROP TABLE IF EXISTS comprobantes_recibidos_import_jobs CASCADE;
        """
    )
