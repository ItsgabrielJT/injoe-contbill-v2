---
id: SPEC-014
status: APPROVED
feature: compras-cartera
created: 2026-12-16
updated: 2026-12-16
author: orchestrator
version: "1.0"
related-specs: ["SPEC-005", "SPEC-006"]
---

> Se trabaja en `main` sobre la base local `contbill_db`. Migraciones nuevas desde 0011 (down_revision 0010).
> Esa base conserva columnas `origin` y tablas `notas_venta*` de una rama eliminada: este sistema no las usa ni las borra.

# Compras, cuentas por pagar/cobrar, pagos y cobros en injoe-contbill-v2

## Context

Se necesita que este sistema tenga compras a proveedores, cuentas por pagar (CxP), pagos, cuentas por cobrar (CxC) y cobros funcionando como en `disar-contbill`. Disar es solo referencia de código y diseño: **no se usa su base de datos ni sus datos**. Las tablas se crean nuevas, en español y con las reglas de este proyecto (`empresa_id`, `punto_emision_id`, `creado_en`...).

## Decisiones del usuario

| Tema | Decisión |
|---|---|
| Factura | Solo se agrega **tipo de crédito**. Sin vendedor, categoría de venta ni número de acta |
| Diseño | Estructura de disar también en login, sidebar, header, footer, chips de estado y enlaces; **colores actuales (azul)** |
| Contabilidad | Fuera. Sin asientos ni columnas CONTABILIDAD / NÚM. ASIENTO |
| Retenciones | Sí en compras. No se emite el comprobante electrónico al SRI. **La retención se resta del saldo por pagar** (difiere de disar): compra $1,150.00 con $20.00 retenidos deja $1,130.00 en CxP; se reparte sobre las cuotas en orden |
| Proveedores | Solo se agrega **grupo de proveedor** |
| Stock | Acción separada tras procesar; directo a bodega, sin tránsito |
| Facturas anteriores | Automático para nuevas, más una acción para generar las de facturas ya autorizadas |
| Extras | Importar XML/RIDE, notas de crédito de proveedor, notas de venta en compras, estado de cuenta y resúmenes |
| Auditoría | Campos de creación, actualización y eliminación iguales a disar |
| Tablas | Filtro avanzado, totales al pie, scroll fijo y responsive |
| PDF y Excel | Un solo diseño y encabezado para todos |
| Módulos existentes | No se mueve ni se quita nada; solo se agrega lo que falte |
| Fuera de alcance | Roles y permisos |

### Supuestos aprobados

1. "Cuentas por pagar de las anteriores" se interpreta como **cuentas por cobrar**, porque nacen de facturas de venta.
2. Factura a **consumidor final** no genera CxC ni admite crédito: no hay cliente a quien cobrar.
3. Sin vendedor no hay "Resumen cartera vendedor". Sí van los de clientes y proveedores.
4. En **facturas** no cambia nada de lo actual (pantallas, flujo SRI, PDF). Solo se agregan el campo opcional TIPO DE CRÉDITO, el cronograma en vivo, el enganche a CxC, las secciones de rastro en el detalle y el motivo al cancelar (hoy no se pide). Sin tipo de crédito, se comporta como contado.
5. En los demás módulos existentes se conservan campos, columnas, orden y flujo. Solo se suman filtro avanzado, totales donde haya montos, scroll fijo, chips y enlaces.
6. La plantilla común de PDF es la factura **que se descarga hoy en este sistema**, no la de disar.

## Auditoría

Igual que en disar, con nombres en español: `creado_por`/`creado_en` (created), `actualizado_por`/`actualizado_en` (updated), `eliminado_por`/`eliminado_en` (deleted). Se agregan `procesado_*` y `anulado_*` en documentos.

- Eliminar es **borrado lógico**: la fila queda y deja de listarse. Los usuarios se toman del JWT, nunca del cuerpo de la petición.
- Cada drawer de detalle tiene la sección AUDITORÍA, y cada módulo la pestaña AUDITORÍA con CREADO POR, CREADO EN, ACTUALIZADO POR, ACTUALIZADO EN, ELIMINADO POR, ELIMINADO EN.
- `proveedores` y `facturas` no reciben estas columnas: ya tienen su propio esquema y no se altera.

## Comportamiento común de tablas, PDF y Excel

| Función | Cómo queda | Origen en disar |
|---|---|---|
| Filtro avanzado | Campo + operador + valor, varias condiciones, chips para quitarlas. Campos validados con lista blanca en backend | `shared/components/data-table/advanced-filter/`, `backend/app/shared/infrastructure/filters/` |
| Filtros rápidos | Los de cada módulo de disar (estado, fechas, proveedor/cliente, formas, cuentas, cartera, solo vencidas) | `filters-popover.tsx` |
| Totales | Fila TOTALES al pie por columna de dinero, calculada en backend sobre **todo lo filtrado**, no solo la página | respuestas de listado |
| Números | Coma para miles y punto para decimales: `$1,234.56`, alineados a la derecha. Un solo formateador | `modules/resumen-cartera/presentation/format.ts` (en-US) |
| Scroll fijo | Encabezado, pie de totales, primera columna y ACCIONES fijos; el scroll ocurre dentro de la tabla | `data-table.tsx`, `table-scroll-registry.ts` |
| Columnas | Menú para mostrar u ocultar | `column-visibility-menu.tsx` |
| Responsive | Móvil, tablet y escritorio: sidebar plegable, columnas fijas se liberan en móvil, drawers y modales a pantalla completa, formularios a una columna | kit compartido |
| Detalle y alta | Detalle en drawer con sus botones dentro; crear y editar en modal | `app-drawer.tsx`, `app-modal.tsx` |

**PDF de documentos:** plantilla común con el mismo encabezado (logo, datos de empresa, recuadro de número y autorización), tabla, totales y pie que la factura actual. La usan compras, notas de venta en compras, retenciones de compra, notas de crédito de proveedor, comprobantes de pago y de cobro. El PDF de retención es un **documento interno**, marcado como no válido ante el SRI, porque no se emite electrónicamente.

**PDF de listados y Excel:** un encabezado común (logo, empresa, RUC, título, filtros aplicados, usuario y fecha), mismos colores, fila de totales y celdas numéricas reales `#,##0.00`. Base: `backend/app/shared/infrastructure/export/` y `pdf/document_layout.py` de disar.

## Funciones especiales y trazabilidad

**Mientras se registra** (factura, compra y nota de venta en compras): sección CRONOGRAMA DE CUOTAS en vivo con # CUOTA, VENCE y MONTO. Se recalcula al cambiar ítems, tipo de crédito o fecha, con la misma regla que usa el backend al guardar. Compras muestra además la vista previa de retenciones.

**En el drawer de detalle:**

| Documento | Secciones |
|---|---|
| Factura | SALIDA DE INVENTARIO, REVERSO DE INVENTARIO, CUENTAS POR COBRAR (cuotas, pagado, saldo), COBROS APLICADOS, ANULACIÓN |
| Compra y nota de venta en compras | INGRESO DE INVENTARIO, REVERSO, CUENTAS POR PAGAR, PAGOS APLICADOS, RETENCIONES (compra), ANULACIÓN |
| Nota de crédito de proveedor | SALIDA POR DEVOLUCIÓN, REVERSO, CUOTAS DESCONTADAS, ANULACIÓN |
| Pago y cobro | CUOTAS AFECTADAS con enlace al documento, ANULACIÓN |

En factura se agregan al detalle actual sin quitar nada. Si la salida o las CxC fallan tras autorizar, se muestra el error con botón REINTENTAR. Hoy el fallo de inventario se oculta en el código.

**Regla para todo registro automático o de segunda acción** (ingreso, salida, reverso, cuota, aplicación): siempre guarda y muestra **tipo y número de comprobante, fecha, usuario y cliente o proveedor**, con enlace al documento. Si es reverso, también el **motivo** y el movimiento original. Ejemplos:

- `SALIDA POR FACTURA 001-001-000000123 · 16/12/2026 · CLIENTE: JUAN PÉREZ · USUARIO: ADMIN`
- `REVERSO POR ANULACIÓN DE COMPRA 001-002-000000045 · 16/12/2026 · PROVEEDOR: ACME S.A. · USUARIO: ADMIN · MOTIVO: ERROR EN CANTIDADES`

Movimientos muestra estos datos en su detalle y en las columnas COMPROBANTE, CLIENTE / PROVEEDOR y USUARIO.

**Al anular** (motivo obligatorio, todo en una transacción):

| Documento | Efecto | Se bloquea si |
|---|---|---|
| Factura | INGRESO de reverso en la misma bodega; cuotas CxC ANULADAS | Tiene cobros vigentes |
| Compra y nota de venta en compras | SALIDA de reverso; cuotas CxP y retenciones ANULADAS | Tiene pagos o notas de crédito vigentes, o falta stock |
| Nota de crédito de proveedor | INGRESO de reverso si fue devolución; las cuotas recuperan saldo | Las cuotas o la compra ya están anuladas |
| Pago o cobro | Las cuotas recuperan saldo y estado | Ya está anulado |

Nada se borra: el documento queda ANULADO y visible con motivo, usuario y fecha en drawer, PDF y Excel.

## Tablas

Comunes en toda tabla principal (no se repiten abajo): `id`, `empresa_id`, `punto_emision_id`, `creado_en`, `actualizado_en`, `creado_por`, `actualizado_por`, `eliminado_en`, `eliminado_por` (FK a `usuarios`). Dinero `NUMERIC(14,2)`.

### Cambios a tablas existentes (solo agregan columnas)

| Tabla | Columnas nuevas |
|---|---|
| `facturas` | `tipo_credito_id` (nullable), `cuentas_cobrar_generadas_en`, `error_cuentas_cobrar`, `error_inventario`, `motivo_anulacion`, `anulado_en`, `anulado_por` |
| `movimientos_inventario` | `origen_tipo`, `origen_id`, `origen_numero`, `origen_fecha`, `tercero_nombre`, `tercero_identificacion`, `usuario_id`, `motivo`, `movimiento_reversado_id` (todas nullable: los movimientos manuales y antiguos siguen igual) |
| `proveedores` | `grupo_proveedor_id` (nullable) |
| `empresas` | `es_agente_retencion` (default false) |

### Catálogos nuevos

| Tabla (origen disar) | Columnas |
|---|---|
| `tipos_credito` (credit_types) | `nombre`, `cuotas`, `periodicidad` (MENSUAL/SEMANAL), `orden`, `aplica_venta`, `aplica_compra`, `activo` |
| `grupos_proveedor` (supplier_groups) | `codigo` (PRV-XXXX), `nombre`, `descripcion`, `activo` |
| `bancos` (banks) | `nombre`, `activo` |
| `cuentas_bancarias` (bank_accounts) | `banco_id`, `numero_cuenta`, `tipo`, `saldo`, `activo` |
| `tipos_retencion` (retention_types) | `tipo` (RENTA/IVA), `codigo_sri`, `porcentaje`, `nombre`, `activo` |
| `sustentos_tributarios` (sri_tax_supports, global) | `codigo`, `descripcion`, `activo` |

Disar detecta crédito semanal buscando "semanal" en el nombre; aquí se usa la columna `periodicidad`. Semillas: Contado (1 cuota), 2, 3, 6 y 12 meses, y sustentos SRI. `formas_pago` ya existe y se reutiliza (`aplica_venta`, `aplica_compra`).

### Compras

| Tabla | Columnas |
|---|---|
| `compras` (purchases) | `numero_documento`, `proveedor_id`, `usuario_id`, `tipo_credito_id`, `sustento_tributario_id`, `bodega_id`, `forma_pago_id`, `numero_autorizacion`, `fecha_autorizacion_sri`, `fecha_emision`, `fecha_vencimiento`, `fecha_pago`, `subtotal_15`, `subtotal_5`, `subtotal_0`, `subtotal_objeto`, `subtotal_exento`, `iva_15`, `iva_5`, `ice`, `irbpnr`, `descuento`, `total`, `estado`, `notas`, `terminos`, `xml_content`, `ruta_xml`, `ruta_pdf`, `inventario_ingresado_en`, `procesado_en`, `procesado_por`, `motivo_anulacion`, `anulado_en`, `anulado_por` |
| `compras_items` (purchase_items) | `compra_id`, `producto_id`, `servicio_id`, `bodega_id`, `codigo`, `descripcion`, `cantidad`, `precio_unitario`, `descuento_porcentaje`, `tipo_impuesto`, `subtotal`, `iva_amount`, `ice_amount`, `irbpnr_amount`, `total`, `movimiento_inventario_id`, `inventario_ingresado_en` |
| `compras_retenciones` (purchase_retention_lines) | `compra_id`, `tipo_retencion_id`, `base_imponible`, `porcentaje`, `valor_retenido` |
| `codigos_producto_proveedor` (supplier_product_codes) | `proveedor_id`, `codigo_proveedor`, `producto_id`, `servicio_id` |
| `notas_venta_compra` + `notas_venta_compra_items` (buyer_sales_notes) | Mismas columnas que compras sin XML, sustento, terminos ni retenciones; `numero_nota` en vez de `numero_documento` |

### Cartera

| Tabla | Columnas |
|---|---|
| `cuentas_por_pagar` (accounts_payable, una fila por cuota) | `proveedor_id`, `compra_id`, `nota_venta_compra_id`, `numero_cuota`, `fecha_emision`, `fecha_vencimiento`, `monto`, `saldo`, `estado`, `moneda` |
| `cuentas_por_cobrar` (accounts_receivable) | `cliente_id`, `factura_id`, `numero_recibo`, `numero_cuota`, `fecha_emision`, `fecha_vencimiento`, `monto`, `saldo`, `estado`, `moneda` |
| `cuentas_por_pagar_cambios` / `cuentas_por_cobrar_cambios` (schedule_changes) | `cuenta_id`, `tipo_documento`, `documento_id`, `numero_cuota`, `campo`, `valor_anterior`, `valor_nuevo`, `cambiado_por`, `cambiado_en` |
| `pagos` (bill_payments) | `numero`, `proveedor_id`, `fecha`, `descripcion`, `total`, `estado`, `procesado_en`, `procesado_por`, `motivo_anulacion`, `anulado_en`, `anulado_por` |
| `pagos_cuotas` (bill_payment_items) | `pago_id`, `cuenta_por_pagar_id`, `monto` |
| `pagos_formas` (bill_payment_methods) | `pago_id`, `forma_pago_id`, `cuenta_bancaria_id`, `numero_documento`, `monto` |
| `cobros`, `cobros_cuotas`, `cobros_formas` (payment_receipts) | Igual que pagos, con `cliente_id` y `cuenta_por_cobrar_id` |

### Notas de crédito de proveedor

| Tabla | Columnas |
|---|---|
| `notas_credito_proveedor` | `numero`, `compra_id`, `proveedor_id`, `tipo` (VALORADA/DEVOLUCION), `motivo_codigo`, `motivo`, `observacion`, `numero_autorizacion`, `clave_acceso`, `fecha_emision`, subtotales, IVA y `total` como compras, `estado`, `inventario_egresado_en`, `aplicado_en`, `procesado_*`, `anulado_*`, `motivo_anulacion` |
| `notas_credito_proveedor_items` | `nota_credito_id`, `compra_item_id`, `producto_id`, `servicio_id`, `bodega_id`, `descripcion`, `cantidad`, `precio_unitario`, `descuento_porcentaje`, `tipo_impuesto`, importes |
| `notas_credito_proveedor_cuotas` / `_aplicaciones` | `nota_credito_id`, `cuenta_por_pagar_id`, `monto` (aplicaciones: `cancelado_en`, `cancelado_por`) |
| `notas_credito_proveedor_reasignaciones` | `nota_credito_id`, `antes`, `despues` (JSONB), `total_antes`, `total_despues`, `cambiado_por`, `cambiado_en` |

### Estados y restricciones

- Compra, NVC y NCP: BORRADOR, PROCESADA, ANULADA. Cuota: PENDIENTE, PARCIAL, PAGADA, ANULADA. Pago y cobro: PROCESADO, ANULADO. "Vencida" se calcula.
- Únicos parciales (sin anuladas ni eliminadas): compra `(empresa_id, proveedor_id, numero_documento)`, igual en NCP y NVC; `numero_documento` de forma de pago por empresa.
- CHECK: producto o servicio, uno solo; `saldo` entre 0 y `monto`; la CxP tiene compra o nota de venta, una sola.

### Columnas de disar que no se copian

`entry_id`, `account_id` y cuentas de compra/venta (contabilidad); `is_transit`, `stock_mode` (tránsito); `serial_numbers` (aquí no hay series); `category_id`; `establishment_id` (lo cubre `punto_emision_id`); `created_by_user_id`, `processed_by_user_id` y `*_by_id` (duplicados legados); `tax_treatment`, `modified_purchase_*`, `document_type` (sin uso).

## Columnas visibles en pantalla (todas en MAYÚSCULAS)

- **PROVEEDORES:** las actuales + GRUPO. Pestaña GRUPOS DE PROVEEDOR.
- **COMPRAS:** NÚM. DOCUMENTO, PROVEEDOR, IDENTIFICACIÓN, FECHA EMISIÓN, FECHA AUTORIZA SRI, TIPO COMPRA, TIPO CRÉDITO, SUBTOTAL, IMPONIBLE, IMPONIBLE 0%, %, I.V.A., TOTAL, PAGADO, RETENCIÓN, SALDO, ESTADO, ACCIONES.
- **CUENTAS POR PAGAR / POR COBRAR:** NOMBRE, TELÉFONO, E-MAIL, TIPO ID., IDENTIFICACIÓN, TIPO DCTO., NÚMERO, FECHA EMISIÓN, # CUOTA, FECHA VENCE, DÍAS, CARTERA, $ CUOTA, $ PAGADO, $ RETENCIÓN, $ SALDO, $ PENDIENTE, CÓD., TOTAL DOCTO, ESTADO.
- **PAGOS / COBROS:** NÚMERO, NÚM. PAGO|COBRO, PROVEEDOR|CLIENTE, IDENTIFICACIÓN, CÓD., EMAIL, FECHA, ESTADO, DOCUMENTOS|VENTAS, FORMAS DE PAGO|COBROS, $ PAGO|COBRO, $ RETENCIONES, $ TOTAL, USUARIO INGRESO, USUARIO PROCESA, FECHA INGRESO, FECHA PROCESA, REFERENCIA, ACCIONES.
- **NOTAS DE CRÉDITO PROVEEDOR:** NÚM. N/C PROVEEDOR, COMPRA, PROVEEDOR, FECHA EMISIÓN, NÚM. AUTORIZACIÓN, TIPO N/C, MOTIVO, SUBTOTAL, I.V.A., TOTAL, APLICADO, POR APLICAR, ESTADO, ACCIONES.
- **NOTAS DE VENTA COMPRAS:** NÚMERO, FECHA EMISIÓN, FECHA VENC., PROVEEDOR, AUTORIZACIÓN, SUBTOTAL, DESCUENTO, TOTAL, SALDO, ESTADO, STOCK, ACCIONES.

## Reglas de negocio (iguales a disar)

- **Compra:** el backend recalcula totales. Procesar exige autorización SRI (10, 37 o 49 dígitos) y fecha; crea las cuotas CxP, guarda retenciones si la empresa es agente y actualiza `productos_proveedores.precio_compra`, todo en una transacción.
- **Stock:** la acción PRODUCTOS crea un movimiento `INGRESO` en inventario, solo con compra procesada y productos con `aplica_inventario`.
- **Anulaciones y reversos:** según la tabla de Funciones especiales.
- **Cuotas:** mensual conserva el día (ajusta a fin de mes), semanal suma 7 días, la última absorbe centavos. Editar el cronograma conserva número de cuotas y total, bloquea cuotas pagadas y deja historial.
- **Pagos y cobros:** sin borrador. Se eligen cuotas, se reparte por vencimiento, se permite abono parcial y se rechaza exceder el saldo. Cuotas con `FOR UPDATE`. Banco y número de documento obligatorios según la forma. Fecha no futura. Anular pide motivo y devuelve el saldo.
- **CxC automática:** al quedar AUTORIZADA una factura de cliente; idempotente. Si falla, la factura sigue autorizada y el error queda en `error_cuentas_cobrar`. Fecha base: `fecha_pago` o `fecha_emision`.
- **Anteriores:** botón GENERAR CUENTAS ANTERIORES en CxC, con vista previa (cantidad y total) y confirmación. Crea una cuota por el total de cada factura autorizada sin CxC. Nacen pendientes.

## Implementación

Se sigue el flujo ASDD del repo: specs en `.github/specs/`, código delegado a `haiku-coder`, revisión de Opus. Al final de cada spec se pregunta por la auditoría de seguridad y se hace commit con `conventional-commits`, sin trailers de IA. Cada fase queda usable y se revisa antes de la siguiente.

| Fase | Contenido | Migración |
|---|---|---|
| 1 | Shell: login, selector de punto, sidebar por secciones, header, footer, chips y enlaces. Kit compartido: tabla con filtro avanzado, totales y scroll fijo, drawer, modal, plantillas PDF y Excel | no |
| 2 | Catálogos (en Configuración) y grupos de proveedor | 0011 |
| 3 | Compras, retenciones, CxP, ingreso y reverso de stock, origen en movimientos | 0012, 0013 (retención en CxP) |
| 4 | Pagos a proveedores | 0014 |
| 5 | Tipo de crédito y cronograma en factura, CxC, rastro de inventario, anulación con motivo, acción de anteriores | 0015 |
| 6 | Cobros | 0016 |
| 7 | Notas de venta en compras (agrega su FK a CxP) y notas de crédito de proveedor | 0017, 0018 |
| 8 | Importar XML/RIDE y homologación | 0019 |
| 9 | Estado de cuenta PDF y resúmenes de cartera | no |
| 10 | Agregados a módulos existentes: filtro avanzado, totales y scroll fijo en sus tablas, sin quitar nada | no |

**Backend** (`backend/app/modules/<modulo>/{domain,application,infrastructure,presentation}`): `compras`, `cuentas_por_pagar`, `pagos`, `cuentas_por_cobrar`, `cobros`, `notas_venta_compra`, `notas_credito_proveedor`; catálogos en `configuracion`. Se adaptan desde `disar-contbill/backend/app/modules/` (`purchases`, `payables`, `bill_payments`, `receivables`, `payment_receipts`, `buyer_sales_notes`, `supplier_credit_notes`) y `invoicing/domain/installments.py`. Los módulos se comunican por Ports y `public.py`. Migraciones con el patrón `backend/sql/NNNN_*.sql` + `backend/alembic/versions/`.

Toques mínimos a código existente:
- `facturacion/application/use_cases/gestionar_facturas.py`: Port de CxC en `_autorizar_factura` y `CancelarFacturaUseCase`.
- `facturacion` schemas, modelo y `factura-form-drawer.tsx`: campo `tipo_credito_id`.
- `inventario/infrastructure/persistence/repositories.py`: método nuevo que registra el movimiento sin commit. `registrar()` queda igual, porque hoy hace commit propio. Los datos de origen se agregan como opcionales en entidad, modelo y respuesta.
- `proveedores`: campo grupo. `app/main.py`: registrar routers.
- `facturacion/infrastructure/pdf_email.py` y `presentation/pdf/invoice-pdf.tsx` **no se modifican**: la plantilla común replica su diseño aparte.

**Frontend:** Tailwind 3, MUI y zod 3 se mantienen. Se agregan `@tanstack/react-query`, `@tanstack/react-table`, `@base-ui/react` y `sonner`. Se portan a `src/shared/components/` la `DataTable`, `AppDrawer`, `AppModal`, `PageHeader`, campos, chips y exportación de disar, adaptados a los tokens azules de `globals.css`. Shell desde `modules/shell` y `modules/auth` de disar. Solo aparecen en el menú las rutas que existen.

**Dependencias de backend:** `openpyxl` (Excel), `pytest` (pruebas) y un lector de PDF para RIDE. `reportlab` ya está.

## Riesgos

- `.claude/launch.json` apunta hoy a **disar-contbill**. Antes de levantar nada se agregan entradas propias para este repo, para no tocar la base de disar.
- Antes de migrar se verifica a qué base apunta `DATABASE_URL` y se pide confirmación al usuario.
- El shell nuevo afecta visualmente a todas las pantallas actuales: se comparan antes y después.

## Verification

1. `source .venv/bin/activate`, `python backend/scripts/migrar.py` dos veces: la segunda no aplica nada.
2. Pruebas `pytest` de dominio: cuotas, reparto, retenciones, cronograma y totales.
3. En navegador local, empresa `injoedev`: compra a 3 meses → procesar → 3 cuotas → ingresar stock → pago parcial → anular pago → saldo restaurado.
4. Factura a crédito en ambiente de pruebas SRI → autorizada → cuotas CxC → cobro → cancelar factura queda bloqueado.
   Además: anular factura y compra sin cobros ni pagos → existencias vuelven a su valor, cuotas ANULADAS, y el movimiento muestra comprobante, fecha, usuario, tercero y motivo.
   El cronograma visto al registrar coincide exactamente con las cuotas creadas.
5. Acción de anteriores ejecutada dos veces: no duplica cuotas.
6. Aislamiento: un usuario de otra empresa o punto no ve ni modifica registros.
7. Totales al pie iguales a la suma en base con filtros y más de una página; filtro avanzado con campo no permitido responde 400.
8. Comparar lado a lado factura, nota de venta, retención y comprobantes en PDF, y los encabezados de todos los Excel.
9. Revisar cada pantalla a 375, 768 y 1440 px. Editar y eliminar un registro y comprobar sus campos de auditoría.
10. PDF de una misma factura idéntico antes y después. Regresión de clientes, productos, servicios, movimientos, proveedores y facturación; `npm run build` sin errores.
