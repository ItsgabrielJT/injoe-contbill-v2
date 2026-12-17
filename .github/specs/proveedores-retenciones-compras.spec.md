---
id: SPEC-015
status: IMPLEMENTED
feature: proveedores-retenciones-compras
created: 2026-12-17
updated: 2026-12-17
author: spec-generator
version: "1.0"
related-specs: ["SPEC-006", "SPEC-014"]
---

> **Estado:** `IMPLEMENTED`
> **Ciclo de vida:** DRAFT → APPROVED → IN_PROGRESS → IMPLEMENTED → DEPRECATED
>
> Se trabaja en `main` sobre la base local `contbill_db`. Fuente de alcance y decisiones: plan aprobado `/Users/gabrieltates/.claude/plans/los-proveedores-asi-como-ancient-hearth-of-f7a44b54-900e-4080-aa8f-de98eb6f7d0b.md`.
> Disar (`/Users/gabrieltates/Desktop/disar-contbill`) es solo referencia de código y diseño. No se usa su base de datos.

---

## 1. REQUERIMIENTOS

### Descripción
Permite asignar tipos de retención a cada proveedor, registrar su ubicación (provincia, cantón, parroquia) y su dirección, y abrir su teléfono en WhatsApp. El formulario de proveedor deja de tener direcciones fiscales. En compras, si la empresa es agente de retención, al elegir un proveedor se precargan sus retenciones marcadas, sin tener que seleccionarlas en cada borrador. El modal de nueva compra y las tablas de proveedores y compras se igualan al diseño de disar, manteniendo los campos propios de contbill (forma de pago, términos, tipo de crédito).

### Requerimiento de Negocio
Clonar de disar-contbill:
- Proveedor con retenciones asignadas (multi-select con chips), ubicación con selects encadenados, teléfono clicable a WhatsApp y sin campos fiscales.
- Compra con precarga de retenciones del proveedor cuando la empresa es agente de retención (`configuracion` → agente de retención).
- Modal "Nueva compra" con el diseño de la imagen de referencia de disar.
- Tabla de proveedores y de compras con las mismas columnas que disar; si faltan campos, se agregan.

Decisiones del usuario: selects provincia/cantón/parroquia con catálogo DPA; diseño de disar con campos de contbill.

### Historias de Usuario

#### HU-01: Asignar retenciones al proveedor

```
Como:        Usuario de la empresa autenticado
Quiero:      Asignar uno o varios tipos de retención a un proveedor
Para:        Que al crear una compra esas retenciones aparezcan ya seleccionadas

Prioridad:   Alta
Estimación:  M
Dependencias: Ninguna
Capa:        Ambas
```

#### Criterios de Aceptación — HU-01

**Happy Path**
```gherkin
CRITERIO-1.1: alta con retenciones
  Dado que:  existen los tipos de retención 1 y 2 activos en mi empresa
  Cuando:    envío POST /api/v1/proveedores/ con tipos_retencion_ids [1, 2]
  Entonces:  la API responde 201 y tipos_retencion contiene los dos tipos con id, tipo, codigo_sri, porcentaje y nombre
```

**Happy Path**
```gherkin
CRITERIO-1.2: edición reemplaza retenciones
  Dado que:  el proveedor tiene asignadas las retenciones 1 y 2
  Cuando:    envío PUT /api/v1/proveedores/{id} con tipos_retencion_ids [3]
  Entonces:  la API responde 200 y tipos_retencion queda solo con la 3
```

**Error Path**
```gherkin
CRITERIO-1.3: retención de otra empresa
  Dado que:  el id 99 pertenece a otra empresa
  Cuando:    envío tipos_retencion_ids [99]
  Entonces:  la API responde 400 y no guarda el proveedor
```

**Edge Case**
```gherkin
CRITERIO-1.4: límite de retenciones
  Dado que:  quiero asignar más de 20 retenciones
  Cuando:    envío tipos_retencion_ids con 21 elementos
  Entonces:  la API rechaza la petición y no guarda cambios
```

#### HU-02: Ubicación del proveedor con selects encadenados

```
Como:        Usuario de la empresa
Quiero:      Elegir provincia, cantón y parroquia del proveedor
Para:        Registrar su ubicación con datos oficiales (DPA Ecuador)

Prioridad:   Media
Estimación:  M
Dependencias: Ninguna
Capa:        Ambas
```

#### Criterios de Aceptación — HU-02

**Happy Path**
```gherkin
CRITERIO-2.1: cascada de catálogo
  Dado que:  abro el formulario de proveedor
  Cuando:    elijo una provincia
  Entonces:  el select de cantón carga solo los cantones de esa provincia, y el de parroquia se limpia
```

**Error Path**
```gherkin
CRITERIO-2.2: cantón que no pertenece a la provincia
  Dado que:  provincia_codigo es "09"
  Cuando:    envío canton_codigo de otra provincia
  Entonces:  la API responde 400
```

#### HU-03: Teléfono clicable a WhatsApp

```
Como:        Usuario de la empresa
Quiero:      Hacer clic en el teléfono de un proveedor y abrir WhatsApp
Para:        Contactarlo sin copiar el número

Prioridad:   Media
Estimación:  S
Dependencias: Ninguna
Capa:        Frontend
```

#### Criterios de Aceptación — HU-03

**Happy Path**
```gherkin
CRITERIO-3.1: enlace wa.me
  Dado que:  un proveedor tiene teléfono "0991234567"
  Cuando:    hago clic en el teléfono en la tabla o en el drawer
  Entonces:  se abre https://wa.me/593991234567 en una pestaña nueva
```

**Error Path**
```gherkin
CRITERIO-3.2: teléfono inválido
  Dado que:  el teléfono no cumple el formato de disar (lib/phone.ts)
  Cuando:    intento guardar el proveedor
  Entonces:  el formulario muestra el error de teléfono y no envía la petición
```

#### HU-04: Precargar retenciones del proveedor en compras

```
Como:        Usuario de la empresa agente de retención
Quiero:      Que al elegir un proveedor en Nueva compra se marquen sus retenciones
Para:        No escogerlas manualmente en cada borrador

Prioridad:   Alta
Estimación:  M
Dependencias: HU-01
Capa:        Ambas
```

#### Criterios de Aceptación — HU-04

**Happy Path**
```gherkin
CRITERIO-4.1: precarga con agente activo
  Dado que:  la empresa tiene es_agente_retencion = true y el proveedor tiene retenciones 1 y 2
  Cuando:    GET /api/v1/compras/catalogos/defaults?proveedor_id=X
  Entonces:  la API responde es_agente_retencion true y tipos_retencion con las retenciones 1 y 2
  Y:         en el modal aparece la sección Retenciones con esas filas marcadas, con base y valor calculados
```

**Happy Path**
```gherkin
CRITERIO-4.2: sin agente no hay retenciones
  Dado que:  la empresa tiene es_agente_retencion = false
  Cuando:    GET /api/v1/compras/catalogos/defaults?proveedor_id=X
  Entonces:  la API responde es_agente_retencion false y tipos_retencion []
  Y:         la sección Retenciones no se muestra en el modal
```

**Error Path**
```gherkin
CRITERIO-4.3: proveedor ajeno
  Dado que:  el proveedor X pertenece a otra empresa o punto
  Cuando:    GET /api/v1/compras/catalogos/defaults?proveedor_id=X
  Entonces:  la API responde 404
```

#### HU-05: Cálculo de retenciones en el backend

```
Como:        Usuario de la empresa agente de retención
Quiero:      Que el backend calcule base y valor de cada retención
Para:        Que los montos no dependan de lo que envía el navegador

Prioridad:   Alta
Estimación:  M
Dependencias: HU-04
Capa:        Backend
```

#### Criterios de Aceptación — HU-05

**Happy Path**
```gherkin
CRITERIO-5.1: retención de renta
  Dado que:  la compra tiene subtotal sin impuestos de 100.00 y una retención RENTA al 1%
  Cuando:    creo la compra con retenciones_ids con esa retención
  Entonces:  la línea guarda base_imponible 100.00, porcentaje 1 y valor_retenido 1.00
```

**Happy Path**
```gherkin
CRITERIO-5.2: retención de IVA
  Dado que:  la compra tiene IVA total de 15.00 y una retención IVA al 30%
  Cuando:    creo la compra con esa retención
  Entonces:  la línea guarda base_imponible 15.00 y valor_retenido 4.50
```

**Error Path**
```gherkin
CRITERIO-5.3: empresa no agente
  Dado que:  es_agente_retencion = false
  Cuando:    envío retenciones_ids no vacío en POST /api/v1/compras/
  Entonces:  la API responde 400 y no crea la compra
```

**Error Path**
```gherkin
CRITERIO-5.4: retención ajena
  Dado que:  la retención 99 no pertenece a mi empresa
  Cuando:    envío retenciones_ids [99]
  Entonces:  la API responde 400
```

#### HU-06: Modal de nueva compra con diseño de disar

```
Como:        Usuario de la empresa
Quiero:      Un modal de nueva compra igual al de disar
Para:        Trabajar con la misma experiencia visual, con los campos de contbill

Prioridad:   Alta
Estimación:  L
Dependencias: HU-04
Capa:        Frontend
```

#### Criterios de Aceptación — HU-06

**Happy Path**
```gherkin
CRITERIO-6.1: estructura del modal
  Dado que:  abro Nueva compra
  Cuando:    el modal se muestra
  Entonces:  título "Nueva compra", descripción "Registra la factura del proveedor como borrador.", tamaño xl, y pie con CANCELAR y GUARDAR BORRADOR
```

**Happy Path**
```gherkin
CRITERIO-6.2: secciones
  Dado que:  el modal está abierto
  Cuando:    reviso el contenido
  Entonces:  aparecen en este orden: cabecera (proveedor, dirección, fechas, tipo, documento, autorización, tipo de crédito, forma de pago, términos, bodega, descripción), DETALLE DE ÍTEMS, RETENCIONES (solo si agente), RESUMEN FINANCIERO con caja TOTAL A PAGAR
```

**Edge Case**
```gherkin
CRITERIO-6.3: búsqueda de proveedor
  Dado que:  escribo en el selector de proveedor
  Cuando:    tengo 3 o más caracteres
  Entonces:  se consulta la API y las opciones muestran "identificación · nombre"
```

### Reglas de Negocio
1. `tipos_retencion_ids` acepta máximo 20 elementos, sin duplicados. Cada id debe ser un tipo de retención activo de la empresa del token.
2. Al guardar un proveedor, las retenciones se reescriben completas (delete + insert). Si el campo no viene en la petición de actualización, no se modifican.
3. Ubicación: `provincia_codigo` (2 dígitos), `canton_codigo` (4 dígitos, debe pertenecer a la provincia) y `parroquia_codigo` (6 dígitos, debe pertenecer al cantón). Son opcionales y pueden enviarse `null` para limpiar.
4. Campos fiscales `direccion_fiscal`, `telefono_fiscal` y `correo_fiscal` se quitan de schemas, DTO y UI. Las columnas siguen en la base de datos y no se escriben ni se borran.
5. Validación de identificación, nombres, teléfono y correo igual que disar. Unicidad por `(empresa_id, punto_emision_id, identificacion)` como hoy.
6. Precarga de retenciones en compras solo si `empresas.es_agente_retencion = true`. Si es false, `tipos_retencion` llega vacío y el modal no muestra la sección.
7. Si la empresa no es agente, cualquier `retenciones_ids` no vacío se rechaza con 400. Aplica a crear, editar, vista previa, procesar y `PATCH /detalles`.
8. Retenciones de compra: se permite un máximo de 20. Solo se guardan retenciones que pertenecen a la empresa del token.
9. Cálculo en backend (el frontend solo muestra vista previa):
   - Base de retención RENTA = subtotal de líneas sin impuestos (después de descuento).
   - Base de retención IVA = IVA total de la compra.
   - `valor_retenido = ROUND(base_imponible * porcentaje / 100, 2)`, redondeo half-up a 2 decimales.
10. El proveedor de una compra debe pertenecer a la empresa y punto del token; si no, 404 en defaults y 400/404 en creación según la validación existente.
11. Tenant desde JWT; nunca desde el cuerpo de la petición.
12. Textos de la UI: datos ingresados por el usuario en MAYÚSCULAS; textos del sistema en formato oración; encabezados de tabla en MAYÚSCULAS (`AGENTS.md`, sección Reglas de texto).

---

## 2. DISEÑO

### Modelos de Datos

#### Entidades afectadas
| Entidad | Almacén | Cambios | Descripción |
|---------|---------|---------|-------------|
| `Proveedor` | `proveedores` | modificada | Se agregan columnas de ubicación. Campos fiscales quedan en DB sin uso en API/UI |
| `ProveedorTipoRetencion` | `proveedor_tipos_retencion` | nueva | Relación proveedor ↔ tipo de retención |
| `TipoRetencion` | `tipos_retencion` | sin cambios | Catálogo existente (`catalogos`) |
| `Empresa` | `empresas` | sin cambios | Usa `es_agente_retencion` existente |
| `Compra` | `compras` | sin cambios de esquema | `retenciones_ids` ya existe en `CompraIn` |

#### Campos — `proveedores` (cambios)
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `provincia_codigo` | varchar(2) | no | catálogo DPA | Código de provincia |
| `canton_codigo` | varchar(4) | no | catálogo DPA, pertenece a la provincia | Código de cantón |
| `parroquia_codigo` | varchar(6) | no | catálogo DPA, pertenece al cantón | Código de parroquia |
| `direccion_fiscal`, `telefono_fiscal`, `correo_fiscal` | varios | no | sin uso | Columnas existentes; no se exponen en API ni UI |

Los nombres de provincia, cantón y parroquia se resuelven desde el catálogo geográfico en código; no se guardan en la tabla.

#### Campos — `proveedor_tipos_retencion`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `proveedor_id` | int FK `proveedores.id` | sí | `ON DELETE CASCADE` | Proveedor |
| `tipo_retencion_id` | int FK `tipos_retencion.id` | sí | debe pertenecer a la empresa | Retención asignada |

#### Índices / Constraints
- PK compuesta `(proveedor_id, tipo_retencion_id)`: evita duplicados.
- Índice en `tipo_retencion_id` para consultas inversas (justificación: borrado y validación de uso).
- CHECK de longitud o formato en los códigos geográficos a nivel de aplicación (no en DB, para no acoplar la migración al catálogo).

#### Migración
- Alembic: nueva revisión a partir del head actual `0018`. Crea `proveedor_tipos_retencion` y agrega las tres columnas nullable a `proveedores`. Sin backfill.
- Numeración definitiva: ver DUDAS en el reporte. `compras-cartera` (SPEC-014) reserva `0019` para importación XML; hay que asignar un número libre.
- Activar `.venv` antes de Alembic: `source .venv/bin/activate`.

### API Endpoints

Prefijo real: `/api/v1` (`settings.API_V1_STR` en `backend/app/core/config.py:26`). Todas las rutas requieren JWT y usan el tenant del token. Errores: 400 validación de negocio, 401 sin token, 404 no encontrado, 422 solo si Pydantic rechaza el tipo o el tamaño (FastAPI por defecto; confirmar con el handler global de validación).

#### Proveedores (existentes, contrato ampliado)

**GET /api/v1/proveedores/** (sin cambios de firma)
- Query: `page`, `size`, `search`, `activo`, `sort`
- Cada ítem incluye los campos de respuesta de abajo, sin campos fiscales.

**POST /api/v1/proveedores/** → 201
- Request:
  ```json
  {
    "identificacion": "1712345678",
    "nombres": "NOMBRE PROVEEDOR",
    "tipo_persona": "PERSONA_NATURAL",
    "razon_social": "string | null",
    "direccion": "string | null",
    "telefono": "string | null",
    "correo": "string | null",
    "provincia_codigo": "09 | null",
    "canton_codigo": "0901 | null",
    "parroquia_codigo": "090101 | null",
    "tipos_retencion_ids": [1, 2],
    "notas": "string | null",
    "activo": true,
    "grupo_proveedor_id": 1
  }
  ```
- Response 201:
  ```json
  {
    "data": {
      "id": 10,
      "identificacion": "1712345678",
      "nombres": "NOMBRE PROVEEDOR",
      "tipo_persona": "PERSONA_NATURAL",
      "razon_social": null,
      "direccion": "string | null",
      "telefono": "string | null",
      "correo": "string | null",
      "provincia_codigo": "09",
      "provincia_nombre": "GUAYAS",
      "canton_codigo": "0901",
      "canton_nombre": "GUAYAQUIL",
      "parroquia_codigo": "090101",
      "parroquia_nombre": "ANCÓN",
      "tipos_retencion": [
        { "id": 1, "tipo": "RENTA", "codigo_sri": "303", "porcentaje": "1.00", "nombre": "HONORARIOS" }
      ],
      "notas": null,
      "activo": true,
      "grupo_proveedor_id": 1,
      "grupo_proveedor_nombre": "string | null",
      "creado_en": "iso8601",
      "actualizado_en": "iso8601"
    },
    "message": "Proveedor creado"
  }
  ```
- Response 400: retención de otra empresa, más de 20, cantón/parroquia que no pertenece al padre.
- Response 409: identificación duplicada en el punto.

**GET /api/v1/proveedores/{id}** → 200 con el mismo `data`; 404 si no existe.

**PUT /api/v1/proveedores/{id}** → 200
- Request: mismos campos que POST, todos opcionales. `tipos_retencion_ids` ausente = no cambia; presente = reemplaza (incluye `[]` para quitar todas).
- Response 200: mismo formato que POST.

**DELETE /api/v1/proveedores/{id}** → 204 (sin cambios).

**Exportación**: `GET /api/v1/proveedores/exportar` deja de incluir columnas fiscales y agrega ubicación y retenciones (alineado a la tabla).

#### Catálogo de retenciones (existente, reutilizado)

**GET /api/v1/tipos-retencion/**
- Query: `page`, `size`, `search`, `activo`
- Uso: buscador del multi-select de proveedor. El frontend filtra por `activo=true`.
- Response: formato paginado del catálogo existente (`crear_router_catalogo`, `backend/app/modules/catalogos/presentation/api/router.py:200`).

No se crea un endpoint nuevo de retenciones para proveedores.

#### Catálogo geográfico (nuevo)

Módulo compartido en `backend/app/modules/catalogos/infrastructure/geo_catalog.py` (datos DPA en código, sin tabla). Router nuevo con prefijo `/catalogos/geo`, registrado en `backend/app/main.py`.

**GET /api/v1/catalogos/geo/provincias**
- Response 200:
  ```json
  [{ "codigo": "09", "nombre": "GUAYAS" }]
  ```

**GET /api/v1/catalogos/geo/cantones?provincia=09**
- Query obligatoria: `provincia` (2 dígitos). 400 si falta o no existe.
- Response 200:
  ```json
  [{ "codigo": "0901", "nombre": "GUAYAQUIL", "provincia_codigo": "09" }]
  ```

**GET /api/v1/catalogos/geo/parroquias?canton=0901**
- Query obligatoria: `canton` (4 dígitos). 400 si falta o no existe.
- Response 200:
  ```json
  [{ "codigo": "090101", "nombre": "ANCÓN", "canton_codigo": "0901" }]
  ```

#### Compras (existentes, contrato ampliado)

**GET /api/v1/compras/catalogos/defaults?proveedor_id=X** (nuevo)
- Debe declararse antes de `GET /{compra_id}` en `backend/app/modules/compras/presentation/api/router.py`.
- Response 200 (objeto directo, sin `data`/`message`, como `catalogos/items`):
  ```json
  {
    "es_agente_retencion": true,
    "direccion": "string | null",
    "tipos_retencion": [
      { "id": 1, "tipo": "RENTA", "codigo_sri": "303", "porcentaje": "1.00", "nombre": "HONORARIOS" }
    ]
  }
  ```
- Response 404: proveedor no existe en el tenant.
- `tipos_retencion` solo tiene datos si `es_agente_retencion = true`; si no, `[]`.

**POST /api/v1/compras/** → 201 (existente)
- `CompraIn.retenciones_ids: list[int]` (máx. 20, default `[]`) ya existe. Reglas nuevas: 400 si la empresa no es agente y la lista no está vacía; 400 si alguna retención no pertenece a la empresa.
- Las líneas de retención (`retenciones` en la respuesta, `RetencionOut`) se recalculan en backend según la regla 9.

**PUT /api/v1/compras/{id}**, **POST /api/v1/compras/vista-previa**, **POST /api/v1/compras/{id}/procesar** (`ProcesarIn.retenciones_ids`), **PATCH /api/v1/compras/{id}/detalles** (`DetallesIn.retenciones_ids`): aplican las mismas validaciones.

**POST /api/v1/compras/vista-previa** (existente)
- Response incluye `retenciones` ya calculadas para la vista previa del modal.

Sin cambios: `GET /api/v1/compras/`, `GET /api/v1/compras/exportar`, `GET /api/v1/compras/catalogos/items`, procesar, ingresar-stock, anular, PDFs.

### Diseño Frontend

#### Shared (nuevo)
| Componente | Archivo | Descripción |
|------------|---------|-------------|
| `WhatsappLink` | `frontend/src/shared/components/whatsapp-link.tsx` | Teléfono clicable a `wa.me` |
| `whatsapp` | `frontend/src/shared/lib/whatsapp.ts` | Construye URL `https://wa.me/593...` desde 0XXXXXXXXX |
| `phone` | `frontend/src/shared/lib/phone.ts` | Normaliza y valida teléfono como disar |
| `UbicacionSelects` | `frontend/src/shared/components/ubicacion-selects.tsx` | Provincia → cantón → parroquia encadenados, consume `/catalogos/geo` |

#### Proveedores
| Componente | Archivo | Descripción |
|------------|---------|-------------|
| `ProveedorFormModal` | `modules/proveedores/presentation/modals/proveedor-form-modal.tsx` | Sin campos fiscales. Agrega UBICACIÓN (`UbicacionSelects`), DIRECCIÓN y `RetencionesMultiSelect` |
| `RetencionesMultiSelect` | `modules/proveedores/presentation/components/retenciones-multi-select.tsx` | Popover con buscador (debounce 250 ms), chips y límite 20 |
| `ProveedoresTableSection` | `modules/proveedores/presentation/sections/proveedores-table-section.tsx` | Columnas de disar `buildColumns` (ver abajo) |
| `ProveedorDetailDrawer` | `modules/proveedores/presentation/sections/proveedor-detail-drawer.tsx` | Muestra ubicación, retenciones y teléfono WhatsApp. Acciones EDITAR y ELIMINAR dentro del drawer |
| Domain | `modules/proveedores/domain/validators.ts`, `labels.ts` | Validaciones y etiquetas de disar |

Columnas de la tabla de proveedores: copiar exactamente las de `buildColumns` de disar (`proveedores-table-section.tsx`, líneas 80-277), con encabezados en MAYÚSCULAS, más GRUPO y ACCIONES de contbill. Las columnas fiscales no aparecen. El teléfono usa `WhatsappLink`. La columna de retenciones usa `formatRetentionsSummary`. La lista exacta se toma del código de disar al implementar, no de esta spec.

#### Compras
| Componente | Archivo | Descripción |
|------------|---------|-------------|
| `CompraFormModal` | `modules/compras/presentation/modals/compra-form-modal.tsx` | Reemplaza el formulario actual de `compra-form.tsx`. AppModal xl |
| `CompraHeaderFields` | `modules/compras/presentation/forms/compra-header-fields.tsx` | Grid `md:grid-cols-2 xl:grid-cols-3` |
| `CompraItemAddRow` | `modules/compras/presentation/forms/compra-item-add-row.tsx` | Fila de alta de ítem |
| `CompraLinesFields` | `modules/compras/presentation/forms/compra-lines-fields.tsx` | Tabla de líneas |
| `CompraRetencionesSection` | `modules/compras/presentation/sections/compra-retenciones-section.tsx` | Solo si `esAgenteRetencion` |
| `CompraSummary` | `modules/compras/presentation/sections/compra-summary.tsx` | Resumen financiero y TOTAL A PAGAR |
| Form values | `modules/compras/presentation/forms/form-values.ts` | Validaciones zod y mapeo a `CompraIn` |
| Cálculos | `modules/compras/domain/retentions.ts`, `calculations.ts` | Vista previa de retenciones, espejo de regla 9 |
| Hook | `modules/compras/presentation/hooks/use-purchases.ts` | Llama `/compras/catalogos/defaults` al elegir proveedor |

Layout del modal:
1. Título "Nueva compra" y descripción "Registra la factura del proveedor como borrador.".
2. Cabecera (`md:grid-cols-2 xl:grid-cols-3`): PROVEEDOR (selector asíncrono, 3+ caracteres, `identificación · nombre`), DIRECCIÓN (solo lectura), FECHA EMISIÓN, FECHA VENCIMIENTO, TIPO COMPRA, SUSTENTO, NÚM. DOCUMENTO, NÚM. AUTORIZACIÓN, TIPO DE CRÉDITO, FORMA DE PAGO, TÉRMINOS, BODEGA, DESCRIPCIÓN. Campos de contbill se conservan.
3. DETALLE DE ÍTEMS: fila de alta (buscador de producto/servicio 3+, CANT., PRECIO, % DESC., AGREGAR) y tabla de líneas con DESCRIPCIÓN / BODEGA, CANT., P. UNIT., % DESC, TARIFA, SUBTOTAL, IVA, ICE, TOTAL.
4. RETENCIONES (solo si la empresa es agente): filas con APLICA, TIPO, CÓDIGO, CONCEPTO, BASE, %, VALOR; botón AGREGAR RETENCIÓN; barra TOTAL RETENIDO. Al elegir proveedor se precargan sus retenciones marcadas.
5. RESUMEN FINANCIERO y caja TOTAL A PAGAR (`compra-summary.tsx`).
6. Pie: CANCELAR y GUARDAR BORRADOR.

Tabla de compras: revisar contra `compras-table-section.tsx` de disar y agregar las columnas que falten. Columnas base de contbill: NÚM. DOCUMENTO, PROVEEDOR, IDENTIFICACIÓN, FECHA EMISIÓN, FECHA AUTORIZA SRI, TIPO COMPRA, TIPO CRÉDITO, SUBTOTAL, IMPONIBLE, IMPONIBLE 0%, %, I.V.A., TOTAL, PAGADO, RETENCIÓN, SALDO, ESTADO, ACCIONES.

Validaciones frontend: mismas reglas que `form-values.ts:98-165` de disar. Payload: `retenciones_ids` = ids de filas marcadas. El frontend no envía montos de retención como fuente de verdad.

#### Páginas
| Página | Ruta | Protegida |
|--------|------|-----------|
| Proveedores | `/proveedores` | sí (sin cambio de ruta) |
| Compras | `/compras` | sí (sin cambio de ruta) |

### Notas de Implementación
> Los campos fiscales quedan en DB: no se borran datos existentes.
> La precarga de retenciones depende de `GET /api/v1/configuracion/agente-retencion` o del campo `es_agente_retencion` de `defaults`; el modal usa el de `defaults`.
> Desactivar el agente oculta la sección y el backend rechaza retenciones nuevas. Las compras ya guardadas con retenciones no se alteran.
> El teléfono se normaliza a formato internacional 593 solo para el enlace; el valor guardado es el que escribió el usuario, normalizado con `phone.ts`.

---

## 3. LISTA DE TAREAS

### Backend

#### Implementación
- [ ] Migración Alembic: tabla `proveedor_tipos_retencion` y columnas `provincia_codigo`, `canton_codigo`, `parroquia_codigo` (numeración según DUDAS)
- [ ] Modelo `ProveedorTipoRetencion` y relación en proveedores
- [ ] Módulo `catalogos/infrastructure/geo_catalog.py` (datos DPA) y router `/catalogos/geo`
- [ ] Schemas de proveedor: quitar campos fiscales, agregar `tipos_retencion_ids`, ubicación y `tipos_retencion` en respuesta
- [ ] Caso de uso proveedor: validar retenciones de la empresa (máx. 20), validar ubicación en cascada, reescribir relación en create/update, validar teléfono con `normalize_and_validate_phone`
- [ ] Endpoint `GET /api/v1/compras/catalogos/defaults`
- [ ] Validación de retenciones en compras según `es_agente_retencion` (crear, editar, vista previa, procesar, detalles)
- [ ] Recalcular base y valor de retención en backend (regla 9)
- [ ] Exportación de proveedores sin campos fiscales

#### Pruebas backend
- [ ] `pytest` en `proveedores` y `compras`: alta/edición con retenciones, rechazo de otra empresa, límite 20, cascada de ubicación
- [ ] `pytest` en compras: defaults con y sin agente, 404 de proveedor ajeno, rechazo de retenciones sin agente, cálculo RENTA e IVA

### Frontend

#### Implementación
- [ ] Shared: `WhatsappLink`, `lib/whatsapp.ts`, `lib/phone.ts`, `UbicacionSelects`
- [ ] Proveedores: `ProveedorFormModal` sin fiscales, con ubicación, dirección y `RetencionesMultiSelect`
- [ ] Proveedores: tabla con columnas de disar, teléfono WhatsApp, drawer con ubicación y retenciones
- [ ] Compras: `CompraFormModal` con layout de disar y campos de contbill
- [ ] Compras: sección Retenciones condicionada por `esAgenteRetencion`, precarga desde `defaults`
- [ ] Compras: `compra-summary.tsx` con TOTAL A PAGAR
- [ ] Compras: tabla con columnas revisadas contra disar
- [ ] Textos según AGENTS.md (mayúsculas en datos y encabezados, formato oración en textos del sistema)

#### Pruebas frontend
- [ ] `npm run build` y `tsc` sin errores
- [ ] Lint sin errores nuevos

### QA
- [ ] Crear proveedor con provincia/cantón/parroquia y 2 retenciones; ver chips en tabla y drawer; clic en teléfono abre `wa.me/593...`
- [ ] Activar agente en Configuración → Nueva compra → elegir proveedor → retenciones marcadas con base y valor; guardar borrador y ver la retención en el detalle
- [ ] Desactivar agente → sección Retenciones oculta y backend rechaza retenciones
- [ ] Comparar el modal visualmente con la imagen de referencia de disar
- [ ] Probar en `injoedev` con `admin@techcorp.com` (credenciales en AGENTS.md)

---

## 4. DECISIONES

1. Migración: `0019_proveedor_retenciones_ubicacion` sobre head `0018`. SPEC-014 (aún no implementada) toma el siguiente número libre.
2. Teléfono: misma regla que disar (`normalize_ec_phone`): se normaliza a `0XXXXXXXXX`; celular `09` o fijo `0[2-7]` enlaza a `https://wa.me/593` + número sin el `0`; otro formato se muestra como texto.
3. Errores de validación de schema: 422 por defecto de Pydantic; reglas de negocio (no agente, retención ajena, proveedor ajeno): 400/404.
