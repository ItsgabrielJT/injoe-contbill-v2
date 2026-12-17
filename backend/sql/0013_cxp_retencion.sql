-- Retención de compra en cuentas por pagar: la retención se RESTA del saldo por pagar al proveedor.
-- Saldo máximo de una cuota = monto - retencion. Idempotente.

ALTER TABLE cuentas_por_pagar
    ADD COLUMN IF NOT EXISTS retencion NUMERIC(14, 2) NOT NULL DEFAULT 0;

ALTER TABLE cuentas_por_pagar DROP CONSTRAINT IF EXISTS ck_cuentas_por_pagar_retencion;
ALTER TABLE cuentas_por_pagar
    ADD CONSTRAINT ck_cuentas_por_pagar_retencion CHECK (retencion >= 0 AND retencion <= monto);

ALTER TABLE cuentas_por_pagar DROP CONSTRAINT IF EXISTS ck_cuentas_por_pagar_saldo;
ALTER TABLE cuentas_por_pagar
    ADD CONSTRAINT ck_cuentas_por_pagar_saldo CHECK (saldo >= 0 AND saldo <= monto - retencion);
