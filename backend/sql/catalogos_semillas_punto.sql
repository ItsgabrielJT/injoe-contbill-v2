-- Semillas de catálogos por punto de emisión: tipos de crédito, bancos y tipos de retención.
-- Una sola sentencia (CTE de escritura) para poder ejecutarla con parámetros en asyncpg y psycopg2.
-- :punto_id = id de punto_emision a sembrar; NULL = todos los puntos existentes (migración 0011).
-- Idempotente: ON CONFLICT DO NOTHING contra los índices únicos parciales.

WITH puntos AS (
    SELECT p.id, p.empresa_id
    FROM puntos_emision p
    WHERE CAST(:punto_id AS INTEGER) IS NULL OR p.id = CAST(:punto_id AS INTEGER)
),
credito AS (
    INSERT INTO tipos_credito (empresa_id, punto_emision_id, nombre, cuotas, periodicidad, orden, aplica_venta, aplica_compra, activo)
    SELECT p.empresa_id, p.id, v.nombre, v.cuotas, v.periodicidad, v.orden, TRUE, TRUE, TRUE
    FROM puntos p
    CROSS JOIN (VALUES
        ('CONTADO', 1, 'MENSUAL', 1),
        ('2 MESES', 2, 'MENSUAL', 2),
        ('3 MESES', 3, 'MENSUAL', 3),
        ('6 MESES', 6, 'MENSUAL', 4),
        ('12 MESES', 12, 'MENSUAL', 5),
        ('4 SEMANAS', 4, 'SEMANAL', 6)
    ) AS v(nombre, cuotas, periodicidad, orden)
    ON CONFLICT DO NOTHING
    RETURNING 1
),
bancos_ins AS (
    INSERT INTO bancos (empresa_id, punto_emision_id, nombre, activo)
    SELECT p.empresa_id, p.id, v.nombre, TRUE
    FROM puntos p
    CROSS JOIN (VALUES
        ('BANCO PICHINCHA'),
        ('BANCO DEL PACÍFICO'),
        ('BANCO DE GUAYAQUIL'),
        ('PRODUBANCO'),
        ('BANCO BOLIVARIANO'),
        ('BANCO INTERNACIONAL'),
        ('BANCO DEL AUSTRO'),
        ('BANCO SOLIDARIO'),
        ('BANCO DE LOJA'),
        ('BANCO PROCREDIT')
    ) AS v(nombre)
    ON CONFLICT DO NOTHING
    RETURNING 1
),
retencion AS (
    INSERT INTO tipos_retencion (empresa_id, punto_emision_id, tipo, codigo_sri, porcentaje, nombre, activo)
    SELECT p.empresa_id, p.id, v.tipo, v.codigo_sri, v.porcentaje, v.nombre, TRUE
    FROM puntos p
    CROSS JOIN (VALUES
        ('IVA', '9', 10, 'RETENCIÓN DE IVA 10'),
        ('IVA', '10', 20, 'RETENCIÓN DE IVA 20'),
        ('IVA', '1', 30, 'RETENCIÓN DE IVA 30'),
        ('IVA', '2', 70, 'RETENCIÓN DE IVA 70'),
        ('IVA', '3', 100, 'RETENCIÓN DE IVA 100'),
        ('RENTA', '312', 2, 'TRANSFERENCIA DE BIENES MUEBLES DE NATURALEZA CORPORAL'),
        ('RENTA', '303', 10, 'HONORARIOS PROFESIONALES Y DEMÁS PAGOS POR SERVICIOS PERSONALES INDEPENDIENTES'),
        ('RENTA', '304', 10, 'SERVICIOS PREDOMINANTEMENTE INTELECTUALES'),
        ('RENTA', '320', 10, 'ARRENDAMIENTO DE BIENES INMUEBLES'),
        ('RENTA', '332', 0, 'COMPRAS NO SUJETAS A RETENCIÓN')
    ) AS v(tipo, codigo_sri, porcentaje, nombre)
    ON CONFLICT DO NOTHING
    RETURNING 1
)
SELECT
    (SELECT COUNT(*) FROM credito) + (SELECT COUNT(*) FROM bancos_ins) + (SELECT COUNT(*) FROM retencion) AS insertadas;
