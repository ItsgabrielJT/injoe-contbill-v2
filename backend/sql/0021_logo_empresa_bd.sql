-- Logo de empresa guardado en BD (empresas.logo BYTEA). Idempotente.
-- El backfill desde ruta_logo lo hace la migración alembic 0021 (lee archivos de LOGO_STORAGE_DIR).

ALTER TABLE empresas
    ADD COLUMN IF NOT EXISTS logo BYTEA;
