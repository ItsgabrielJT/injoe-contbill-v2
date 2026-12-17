---
id: SPEC-016
status: IMPLEMENTED
feature: comprobantes-recibidos
created: 2026-12-17
updated: 2026-12-17
author: haiku-coder
version: "1.0"
related-specs: ["SPEC-015", "SPEC-014"]
---

> **Estado:** `IMPLEMENTED`.
> **Ciclo de vida:** DRAFT → APPROVED → IN_PROGRESS → IMPLEMENTED → DEPRECATED
>
> Fuente de alcance y decisiones: plan aprobado `/Users/gabrieltates/.claude/plans/jazzy-launching-clover-of-9368af2c-26dc-46a3-820b-f3726db0f1de.md`.
> Origen (solo referencia de código y diseño): `/Users/gabrieltates/Desktop/disar-contbill/.github/specs/comprobantes-recibidos.spec.md` y `backend/app/modules/received_vouchers/`. No se usa la base de datos de disar.
> Lo no indicado en esta spec no se implementa. Las decisiones abiertas están en la sección 4.

---

## 1. REQUERIMIENTOS

### Descripción
Módulo para recibir comprobantes electrónicos de compra emitidos a la empresa. Se cargan desde el SRI (TXT de comprobantes recibidos, XML o clave de acceso). Cada ítem se homologa con un producto o un servicio, y el comprobante se envía a Compras como borrador para el flujo contable normal de injoe. La homologación reusa las tablas de injoe: `codigos_producto_proveedor` (código del proveedor → producto o servicio) y `productos_proveedores.precio_compra`, de modo que lo que se homologa aquí también sirve en Importar compra.

### Requerimiento de Negocio
Recibir facturas de compra del SRI mediante TXT, XML o clave de acceso; homologar cada ítem con producto o servicio; enviarlas a Compras como borrador. Mantener la misma funcionalidad, columnas, filtros, drawer y flujo de homologación que el módulo de disar.

Diferencias de partida:
- Injoe no tiene tablas legadas de comprobantes recibidos. La tabla `comprobantes_recibidos` empieza vacía. No se migran datos de disar.
- Injoe no tiene códigos de permiso. Todos los endpoints exigen solo JWT (tenant por el token).
- Nombres en español: módulo `comprobantes_recibidos`, API `/api/v1/comprobantes-recibidos`, tablas `comprobantes_recibidos*`.

### Historias de Usuario

#### HU-01: Cargar comprobantes desde TXT del SRI

```
Como:        Usuario autenticado de la empresa
Quiero:      subir el TXT de comprobantes recibidos descargado del SRI
Para:        incorporar de una vez todas las facturas del periodo

Prioridad:   Alta
Estimación:  L
Dependencias: Ninguna
Capa:        Ambas
```

**Happy Path**
```gherkin
CRITERIO-1.1: carga de TXT válido crea un job en segundo plano
  Dado que:  el usuario está en Comprobantes recibidos y el archivo es un TXT del SRI de máximo 2 MB con cabecera válida
  Cuando:    sube el archivo con "Cargar TXT"
  Entonces:  se crea un job con estado PENDIENTE, la respuesta es 202 con el id del job y la página muestra el panel de progreso
```

```gherkin
CRITERIO-1.2: solo se cargan facturas, el resto se omite
  Dado que:  el TXT contiene filas de tipos distintos a FACTURA
  Cuando:    el worker procesa el job
  Entonces:  cada fila que no es factura queda como línea OMITIDO con motivo "Tipo de comprobante no soportado"
```

```gherkin
CRITERIO-1.3: progreso
  Dado que:  un job está en curso
  Cuando:    el front consulta el estado cada 2 segundos
  Entonces:  la barra de progreso muestra cargadas, omitidas y errores, y el usuario puede seguir trabajando con los comprobantes ya cargados
```

**Error Path**
```gherkin
CRITERIO-1.4: archivo que no es TXT del SRI
  Dado que:  el archivo supera 2 MB, no tiene extensión .txt o su cabecera no coincide con el formato del SRI
  Cuando:    el usuario lo sube
  Entonces:  la respuesta es 422 con "El archivo no es un TXT de comprobantes recibidos del SRI" (o "El archivo supera el tamaño máximo de 2 MB") y no se crea ningún job
```

```gherkin
CRITERIO-1.5: fallo al consultar el SRI para una clave
  Dado que:  la consulta al SRI falla para una clave de acceso del job
  Cuando:    el worker procesa esa línea
  Entonces:  la línea queda ERROR con el motivo "No se pudo consultar el SRI", el resto del job continúa y el job no se cancela
```

**Edge Case**
```gherkin
CRITERIO-1.6: clave ya existente en la empresa
  Dado que:  una clave de acceso del TXT ya existe como comprobante de la empresa
  Cuando:    el worker procesa la línea
  Entonces:  la línea queda OMITIDO con motivo "Ya creada" y no se duplica el comprobante
```

```gherkin
CRITERIO-1.7: concurrencia contra el SRI
  Dado que:  un job tiene más de 4 claves pendientes
  Cuando:    el worker consulta el SRI
  Entonces:  como máximo 4 consultas están en vuelo a la vez (semáforo de concurrencia 4)
```

```gherkin
CRITERIO-1.8: job reanudable
  Dado que:  un job quedó a medias (reinicio del servidor o error general)
  Cuando:    el servidor arranca (lifespan) o el usuario reintenta fallidos
  Entonces:  solo se procesan las líneas PENDIENTE; las CREADO u OMITIDO no se repiten
```

**Reglas de la carga TXT**
- Cabecera TAB de 12 columnas, en este orden (comparación sin distinguir mayúsculas): `RUC_EMISOR`, `RAZON_SOCIAL_EMISOR`, `TIPO_COMPROBANTE`, `SERIE_COMPROBANTE`, `CLAVE_ACCESO`, `FECHA_AUTORIZACION`, `FECHA_EMISION`, `IDENTIFICACION_RECEPTOR`, `VALOR_SIN_IMPUESTOS`, `IVA`, `IMPORTE_TOTAL`, `NUMERO_DOCUMENTO_MODIFICADO`.
- Fechas en dd/mm/yyyy; decimales con punto (acepta `.77`). Codificación UTF-8 o Latin-1.
- Tamaño máximo 2 MB. Extensión `.txt`.
- Un solo job activo por empresa: si ya hay uno PENDIENTE o EN_CURSO, responde 409 "Ya hay una carga en curso".

#### HU-02: Cargar comprobantes desde XML o por clave de acceso

```
Como:        Usuario autenticado de la empresa
Quiero:      cargar uno o varios XML de factura, o pegar claves de acceso
Para:        incorporar comprobantes sueltos que no están en el TXT del periodo

Prioridad:   Alta
Estimación:  M
Dependencias: HU-01
Capa:        Ambas
```

```gherkin
CRITERIO-2.1: varios XML a la vez
  Dado que:  el usuario selecciona hasta 20 archivos XML de factura válidos (2 MB cada uno como máximo)
  Cuando:    confirma la carga
  Entonces:  cada XML válido crea un comprobante con su xml_contenido, y la respuesta lista por archivo: CREADO con id, OMITIDO o ERROR
```

```gherkin
CRITERIO-2.2: claves de acceso (una o varias)
  Dado que:  el usuario pega de 1 a 50 claves de acceso, una por línea
  Cuando:    confirma la carga
  Entonces:  el sistema consulta el XML en el SRI por cada clave y crea el comprobante; la respuesta indica por clave si quedó CREADO, OMITIDO o ERROR
```

```gherkin
CRITERIO-2.3: XML que no es factura
  Dado que:  el archivo no es un XML de factura autorizada válido
  Cuando:    el usuario lo carga
  Entonces:  ese archivo queda ERROR con motivo "El XML no es una factura válida" y los demás archivos del lote siguen su curso (la respuesta sigue siendo 201)
```

```gherkin
CRITERIO-2.4: clave con formato inválido
  Dado que:  una clave pegada no tiene 49 dígitos numéricos
  Cuando:    el usuario confirma
  Entonces:  el formulario la rechaza con "La clave de acceso debe tener 49 dígitos" y no se envía al servidor
  Y:         si llega igualmente al servidor, esa clave queda ERROR con el mismo motivo y las demás siguen
```

```gherkin
CRITERIO-2.5: clave ya existente
  Dado que:  la clave pegada ya existe en la empresa
  Cuando:    el usuario confirma
  Entonces:  se informa OMITIDO con motivo "Ya creada" para esa clave y no se consulta de nuevo al SRI
```

```gherkin
CRITERIO-2.6: receptor que no corresponde a la empresa
  Dado que:  la identificación del receptor del XML o del TXT no es el RUC de la empresa ni su cédula base (primeros 10 dígitos del RUC)
  Cuando:    se intenta crear el comprobante
  Entonces:  se rechaza con ERROR "Receptor no corresponde a la empresa" y no se crea
```

#### HU-03: Listar y filtrar comprobantes recibidos

```
Como:        Usuario autenticado de la empresa
Quiero:      ver los comprobantes recibidos de la empresa, del más nuevo al más antiguo
Para:        revisar qué compras están pendientes de homologar o enviar

Prioridad:   Alta
Estimación:  M
Dependencias: HU-01
Capa:        Ambas
```

```gherkin
CRITERIO-3.1: listado por defecto
  Dado que:  existen comprobantes de la empresa
  Cuando:    el usuario abre la página
  Entonces:  se listan ordenados por fecha de emisión descendente, 50 por página, con las columnas de la sección 2 (UI)
```

```gherkin
CRITERIO-3.2: filtros por fecha, estado y búsqueda
  Dado que:  el usuario define fecha desde, fecha hasta, estado y/o texto libre q
  Cuando:    aplica los filtros
  Entonces:  la tabla muestra solo los comprobantes que cumplen todos los filtros; q busca en número de documento, RUC emisor, razón social y número de autorización
```

```gherkin
CRITERIO-3.3: chip de proveedor
  Dado que:  un RUC emisor no está registrado como proveedor
  Cuando:    se muestra la fila
  Entonces:  el RUC aparece en chip rojo; si está registrado, en chip azul
```

```gherkin
CRITERIO-3.4: abrir detalle
  Dado que:  la tabla muestra un comprobante
  Cuando:    el usuario hace clic en el N° AUTORIZACIÓN
  Entonces:  se abre el drawer de detalle (HU-04)
```

#### HU-04: Ver el detalle de un comprobante en drawer

```
Como:        Usuario autenticado de la empresa
Quiero:      abrir un drawer con la cabecera, el proveedor, los totales y las pestañas de ítems y homologados
Para:        revisar un comprobante sin salir del listado

Prioridad:   Alta
Estimación:  M
Dependencias: HU-03
Capa:        Ambas
```

```gherkin
CRITERIO-4.1: pestaña Ítems
  Dado que:  el usuario abrió un comprobante
  Cuando:    está en la pestaña Ítems
  Entonces:  se muestran los campos del XML por ítem (sección 2, ItemComprobanteOut), una casilla de selección, el botón Homologar y el chip Homologado cuando aplica
```

```gherkin
CRITERIO-4.2: pestaña Homologados
  Dado que:  el comprobante tiene ítems homologados
  Cuando:    el usuario abre la pestaña Homologados
  Entonces:  se separan los ítems enlazados a PRODUCTOS y a SERVICIOS
```

```gherkin
CRITERIO-4.3: comprobante sin XML
  Dado que:  el comprobante tiene tiene_xml = false (caso excepcional, p. ej. carga manual sin XML)
  Cuando:    se abre el drawer
  Entonces:  se muestran los datos existentes y la opción Volver a consultar XML (HU-09)
```

**Error Path**
```gherkin
CRITERIO-4.4: comprobante inexistente o de otra empresa
  Dado que:  el id no existe o pertenece a otra empresa
  Cuando:    se solicita el detalle
  Entonces:  la respuesta es 404 con "Comprobante no encontrado"
```

#### HU-05: Homologar un ítem con producto o servicio

```
Como:        Usuario autenticado de la empresa
Quiero:      homologar cada ítem con un producto o un servicio del catálogo
Para:        que el comprobante pueda enviarse a Compras con datos correctos

Prioridad:   Alta
Estimación:  L
Dependencias: HU-04
Capa:        Ambas
```

```gherkin
CRITERIO-5.1: crear producto desde el ítem
  Dado que:  el ítem no está homologado
  Cuando:    el usuario elige Crear producto
  Entonces:  se abre un modal con código y nombre tomados del SRI, IVA tomado del XML, unidad y categoría (obligatoria); al guardar se crea el producto en inventario y el ítem queda homologado
```

```gherkin
CRITERIO-5.2: enlazar producto existente
  Dado que:  el ítem no está homologado
  Cuando:    el usuario elige un producto existente
  Entonces:  el ítem queda enlazado a ese producto y aparece el chip Homologado
```

```gherkin
CRITERIO-5.3: asignar servicio
  Dado que:  el ítem no está homologado
  Cuando:    el usuario elige un servicio existente
  Entonces:  el ítem queda enlazado al servicio, sin precio de proveedor (regla 4)
```

```gherkin
CRITERIO-5.4: deshacer o cambiar la homologación
  Dado que:  el comprobante no está en REGISTRADO
  Cuando:    el usuario deshace o cambia la homologación de un ítem
  Entonces:  el enlace anterior se quita (o se reemplaza), el chip vuelve a pendiente y el estado del comprobante se recalcula
```

**Error Path**
```gherkin
CRITERIO-5.5: homologar un comprobante ya enviado a Compras
  Dado que:  el comprobante está en REGISTRADO
  Cuando:    el usuario intenta homologar, cambiar o deshacer un ítem
  Entonces:  la respuesta es 409 con "El comprobante ya fue enviado a Compras"
```

```gherkin
CRITERIO-5.6: categoría obligatoria
  Dado que:  el usuario crea un producto desde el ítem
  Cuando:    no selecciona categoría
  Entonces:  el formulario no permite guardar y muestra el error de campo obligatorio; el backend responde 422 si llega sin categoria_id
```

**Edge Case**
```gherkin
CRITERIO-5.7: homologar sin proveedor registrado
  Dado que:  el RUC emisor no está registrado como proveedor
  Cuando:    el usuario homologa ítems
  Entonces:  la homologación se permite; el envío a Compras (HU-11) sí exige proveedor
```

```gherkin
CRITERIO-5.8: tarifa de IVA sin equivalente en injoe
  Dado que:  el ítem tiene codigoPorcentaje 2, 3, 8 o 10 (sin equivalente en el tipo de IVA de injoe)
  Cuando:    el usuario intenta crear producto con ese ítem
  Entonces:  el tipo de IVA del producto se pide al usuario en el modal (no se preselecciona), y la homologación a producto existente o servicio se permite
  Y:         el envío a Compras de ese comprobante responde ERROR "La tarifa de IVA del ítem no es compatible con compras" (regla 8)
```

#### HU-06: Homologación masiva con modal

```
Como:        Usuario autenticado de la empresa
Quiero:      homologar varios ítems a la vez, con una fila por ítem y la opción de aplicar a todos
Para:        reducir el trabajo en comprobantes con muchos ítems

Prioridad:   Media
Estimación:  M
Dependencias: HU-05
Capa:        Ambas
```

```gherkin
CRITERIO-6.1: lote con una fila por ítem
  Dado que:  el usuario seleccionó varios ítems con las casillas
  Cuando:    pulsa Homologar
  Entonces:  se abre un modal con una fila por ítem para elegir producto, servicio o crear producto
```

```gherkin
CRITERIO-6.2: aplicar a todos
  Dado que:  el modal está abierto
  Cuando:    el usuario elige "Aplicar a todos" con un producto o servicio
  Entonces:  esa elección se copia a todas las filas, y el usuario puede ajustar filas individualmente antes de confirmar
```

```gherkin
CRITERIO-6.3: confirmación inválida
  Dado que:  alguna fila no tiene destino o su categoría falta (al crear producto)
  Cuando:    el usuario confirma
  Entonces:  ninguna fila se guarda (operación todo o nada), se resaltan las filas con error y el backend responde 422 con la fila (campo fila)
```

#### HU-07: Memoria de códigos de proveedor (auto-homologación)

```
Como:        Usuario autenticado de la empresa
Quiero:      que los códigos que un proveedor usa para un producto ya homologado se reconozcan al cargar
Para:        no homologar dos veces el mismo ítem de un proveedor recurrente

Prioridad:   Media
Estimación:  S
Dependencias: HU-05
Capa:        Backend
```

```gherkin
CRITERIO-7.1: auto-homologar al cargar
  Dado que:  existe una fila en codigos_producto_proveedor para el proveedor registrado, la empresa, el punto y el código principal del ítem
  Cuando:    se carga un comprobante de ese proveedor
  Entonces:  el ítem sale homologado con el producto o servicio de esa fila
```

```gherkin
CRITERIO-7.2: sin memoria, no se homologa
  Dado que:  no existe fila para ese proveedor y código
  Cuando:    se carga el comprobante
  Entonces:  el ítem queda PENDIENTE
```

#### HU-08: Registrar proveedores no registrados (individual y en lote)

```
Como:        Usuario autenticado de la empresa
Quiero:      registrar como proveedores los RUC emisores que no existen, en lote o uno a uno
Para:        poder enviar los comprobantes a Compras

Prioridad:   Alta
Estimación:  M
Dependencias: HU-03
Capa:        Ambas
```

```gherkin
CRITERIO-8.1: modal en lote con todos los emisores no registrados
  Dado que:  existen RUC emisores no registrados en el punto
  Cuando:    el usuario pulsa el botón Proveedores
  Entonces:  se abre un modal con una fila por proveedor no registrado, prellenado con identificación, razón social y dirección del XML
```

```gherkin
CRITERIO-8.2: campos del formulario de proveedores
  Dado que:  el modal muestra un proveedor
  Cuando:    el usuario revisa la fila
  Entonces:  aparecen los campos del formulario de proveedores de injoe (identificación, tipo de persona, nombres, razón social, dirección, grupo) y cada fila puede desmarcarse
```

```gherkin
CRITERIO-8.3: registro individual
  Dado que:  el usuario hace clic en un RUC rojo
  Cuando:    se abre el modal individual
  Entonces:  se guarda solo ese proveedor y el chip pasa a azul
```

**Error Path**
```gherkin
CRITERIO-8.4: proveedor duplicado o datos inválidos
  Dado que:  una fila tiene identificación ya registrada en el punto o un campo obligatorio vacío
  Cuando:    el usuario guarda el lote
  Entonces:  esa fila responde ok = false con motivo, y las demás se guardan (cada fila en su propia transacción, decisión 6)
```

**Edge Case**
```gherkin
CRITERIO-8.5: solo datos del proveedor son editables
  Dado que:  el usuario tiene el detalle abierto
  Cuando:    intenta editar un dato del comprobante (cabecera o ítem)
  Entonces:  el campo no es editable; el único dato editable desde el comprobante es el proveedor (registro en HU-08)
```

#### HU-09: Volver a consultar el XML de un comprobante

```
Como:        Usuario autenticado de la empresa
Quiero:      volver a consultar el XML en el SRI para un comprobante sin xml_contenido
Para:        completar su XML

Prioridad:   Baja
Estimación:  S
Dependencias: HU-04
Capa:        Backend
```

```gherkin
CRITERIO-9.1: reconsulta exitosa
  Dado que:  el comprobante tiene numero_autorizacion (clave de acceso)
  Cuando:    el usuario pulsa Volver a consultar XML
  Entonces:  se consulta el SRI, se guarda xml_contenido y la respuesta es el detalle actualizado; los datos existentes no se pierden
```

```gherkin
CRITERIO-9.2: SRI no responde
  Dado que:  el SRI no responde o rechaza la consulta
  Cuando:    el usuario reconsulta
  Entonces:  la respuesta es 502 con "No se pudo consultar el SRI" y el comprobante no cambia
```

#### HU-10: Eliminar un comprobante pendiente

```
Como:        Usuario autenticado de la empresa
Quiero:      eliminar un comprobante cargado por error
Para:        mantener el listado limpio

Prioridad:   Media
Estimación:  S
Dependencias: HU-03
Capa:        Ambas
```

```gherkin
CRITERIO-10.1: eliminar en PENDIENTE
  Dado que:  el comprobante está en PENDIENTE
  Cuando:    el usuario lo elimina y confirma en el modal
  Entonces:  se borran la cabecera y sus ítems (borrado duro) y se registra un evento ELIMINAR con valores_anteriores
```

**Error Path**
```gherkin
CRITERIO-10.2: eliminar en otro estado
  Dado que:  el comprobante está en PROCESADO, HOMOLOGADO o REGISTRADO
  Cuando:    se intenta eliminar
  Entonces:  la respuesta es 409 con "Solo se pueden eliminar comprobantes pendientes"
```

#### HU-11: Enviar comprobantes a Compras como borrador

```
Como:        Usuario autenticado de la empresa
Quiero:      enviar uno o varios comprobantes homologados a Compras como borrador
Para:        que sigan el flujo contable normal de compras

Prioridad:   Alta
Estimación:  L
Dependencias: HU-05, HU-08
Capa:        Ambas
```

```gherkin
CRITERIO-11.1: un borrador por comprobante
  Dado que:  el usuario selecciona varios comprobantes HOMOLOGADO con proveedor registrado
  Cuando:    pulsa Enviar a compras
  Entonces:  se crea un borrador de compra por comprobante (proveedor, número, fecha, líneas homologadas, IVA, número de autorización y xml), se enlaza comprobante↔compra y el estado pasa a REGISTRADO
```

**Error Path**
```gherkin
CRITERIO-11.2: proveedor no registrado
  Dado que:  un comprobante seleccionado tiene RUC emisor no registrado
  Cuando:    el usuario envía
  Entonces:  ese comprobante responde ok = false con "El proveedor no está registrado" y el resto se procesa
```

```gherkin
CRITERIO-11.3: comprobante no homologado completamente
  Dado que:  el comprobante está en PENDIENTE o PROCESADO
  Cuando:    el usuario intenta enviarlo
  Entonces:  responde ok = false con "Todos los ítems deben estar homologados"
```

**Edge Case**
```gherkin
CRITERIO-11.4: comprobante ya enviado
  Dado que:  el comprobante ya está REGISTRADO
  Cuando:    se incluye en una selección
  Entonces:  responde ok = false con "Ya enviado a Compras" y no se crea otro borrador
```

#### HU-12: Registrar precio de proveedor al homologar productos

```
Como:        Sistema (efecto de HU-05 y HU-06)
Quiero:      guardar el precio unitario del XML como precio de compra del producto para ese proveedor
Para:        que Compras y Productos tengan el último precio de compra por proveedor

Prioridad:   Alta
Estimación:  M
Dependencias: HU-05
Capa:        Backend
```

```gherkin
CRITERIO-12.1: homologar producto actualiza precio
  Dado que:  un ítem se homologa a un producto, el comprobante tiene proveedor registrado y el precio sin impuesto es mayor que 0
  Cuando:    se confirma la homologación
  Entonces:  productos_proveedores de (producto, proveedor) se crea o se actualiza con precio_compra = precio sin impuesto del ítem
```

```gherkin
CRITERIO-12.2: servicios no generan precio
  Dado que:  el ítem se homologa a un servicio
  Cuando:    se confirma
  Entonces:  no se escribe en productos_proveedores ni servicios_proveedores
```

```gherkin
CRITERIO-12.3: deshacer no borra el precio
  Dado que:  un ítem homologado a producto tuvo precio escrito
  Cuando:    el usuario deshace la homologación
  Entonces:  el precio_compra registrado se mantiene (no hay historial de precios en injoe, ver decisión 3)
```

**Edge Case**
```gherkin
CRITERIO-12.4: sin doble escritura por compra procesada
  Dado que:  un comprobante fue enviado a Compras y la compra se procesa
  Cuando:    ProcesarCompra actualiza precio_compra
  Entonces:  se escribe el mismo proveedor y producto con el precio de la línea de compra; el resultado es una sola fila por (producto, proveedor) y no hay conteo doble (decisión 3)
```

#### HU-13: Pestaña Proveedores en Productos

**Fuera de alcance de esta spec** (decisión 3). No se implementa en esta fase.

#### HU-14: Costo promedio ponderado en facturación y nota de venta

**Fuera de alcance de esta spec** (decisión 3). injoe guarda un solo precio_compra por producto y proveedor, sin historial de cantidades, así que no hay promedio ponderado que portar. Los costos de venta de injoe no cambian.

#### HU-15: Auditoría de comprobantes recibidos

```
Como:        Usuario autenticado de la empresa
Quiero:      consultar los eventos de los comprobantes recibidos
Para:        saber quién cargó, homologó, eliminó o envió cada comprobante

Prioridad:   Media
Estimación:  S
Dependencias: HU-01
Capa:        Ambas
```

```gherkin
CRITERIO-15.1: eventos registrados
  Dado que:  ocurre una carga, homologación, deshacer, registro de proveedor, eliminación, envío o reconsulta de XML
  Cuando:    la acción se completa
  Entonces:  se guarda un evento en comprobantes_recibidos_eventos con usuario, acción, fecha, valores_anteriores y valores_nuevos
```

```gherkin
CRITERIO-15.2: pestaña Auditoría
  Dado que:  el usuario abre la pestaña Auditoría
  Cuando:    filtra por fecha
  Entonces:  ve la tabla de eventos con el mismo estilo que la pestaña Auditoría de Cobros, filtrable por fecha desde y hasta
```

#### HU-16: Menú

```
Como:        Usuario autenticado
Quiero:      encontrar Comprobantes recibidos en el menú
Para:        acceder al módulo

Prioridad:   Alta
Estimación:  S
Dependencias: Ninguna
Capa:        Frontend
```

```gherkin
CRITERIO-16.1: menú
  Dado que:  el usuario abre el menú lateral
  Cuando:    revisa la sección Compras
  Entonces:  aparece la opción "Comprobantes recibidos" (ruta /comprobantes-recibidos)
```

```gherkin
CRITERIO-16.2: sin permisos de catálogo
  Dado que:  el backend y el frontend no tienen códigos de permiso
  Cuando:    cualquier usuario autenticado usa el módulo
  Entonces:  todos los endpoints responden según JWT; no se muestran pestañas ocultas (Auditoría siempre visible)
```

### Reglas de Negocio

1. **Estados** (`estado`, CHECK en BD): `PENDIENTE` (ningún ítem homologado), `PROCESADO` (algunos homologados), `HOMOLOGADO` (todos), `REGISTRADO` (enviado a Compras; final, no admite cambios de homologación). No hay estado de error en el comprobante: los fallos viven en las líneas del job.
2. **Eliminar:** solo en PENDIENTE; borrado duro de cabecera e ítems con evento ELIMINAR.
3. **Homologar** es válido sin proveedor; **enviar a Compras** exige proveedor registrado en el punto.
4. **Precio de compra:** se escribe en `productos_proveedores.precio_compra` solo para productos, con el precio sin impuesto del ítem, si hay proveedor registrado y precio > 0. Servicios no escriben precio.
5. **Memoria de códigos:** al homologar con proveedor registrado y código principal no vacío, se hace upsert en `codigos_producto_proveedor` por (empresa, punto, proveedor, codigo_proveedor). Deshacer NO borra la memoria; homologar con otro destino la reemplaza.
6. **Tenant:** todo filtra por `empresa_id` del token; las filas que dependen de punto (job, comprobante, códigos, proveedores) usan `punto_emision_id` del token en la carga.
7. **Recalcular en backend:** estado, totales, descuentos y tipo de IVA se calculan en el backend. Ningún request acepta totales.
8. **IVA a Compras:** el `codigoPorcentaje` del XML se mapea al tipo de IVA de injoe (tabla de la sección 2, "Mapeo de IVA"). Sin equivalente → ERROR en el envío.
9. **Textos de UI** (`AGENTS.md`, "Reglas de texto"): datos del usuario (RUC, razón social, códigos, descripciones, nombres) en MAYÚSCULAS; textos del sistema (botones, títulos, labels, badges, mensajes, nombres de opciones de menú) en formato oración; encabezados de columnas de tabla en MAYÚSCULAS. Los motivos de error del backend son texto del sistema (mayúscula inicial).
10. **Lotes:** registro de proveedores y envío a Compras procesan fila a fila, cada fila en su propia transacción, con resultado por fila. La homologación masiva es todo o nada.
11. **Dinero y fecha:** formatos de compras de injoe (`money-input`, formateadores de fecha y moneda usados en `modules/compras`).

---

## 2. DISEÑO

### Modelos de Datos

#### Entidades afectadas
| Entidad | Tabla | Cambios | Descripción |
|---------|-------|---------|-------------|
| `ComprobanteRecibidoModel` | `comprobantes_recibidos` | nueva | Cabecera del comprobante |
| `ComprobanteRecibidoItemModel` | `comprobantes_recibidos_items` | nueva | Ítems del comprobante |
| `ComprobanteRecibidoImportJobModel` | `comprobantes_recibidos_import_jobs` | nueva | Job de carga TXT |
| `ComprobanteRecibidoImportJobLineaModel` | `comprobantes_recibidos_import_job_lineas` | nueva | Una línea por clave del TXT |
| `ComprobanteRecibidoEventoModel` | `comprobantes_recibidos_eventos` | nueva | Auditoría |
| `CodigoProductoProveedorModel` | `codigos_producto_proveedor` | sin cambios (existente, 0012) | Memoria de códigos |
| `ProductoProveedorModel` | `productos_proveedores` | sin cambios (existente) | Escribe `precio_compra` |
| `CompraModel` | `compras` | sin cambios (existente) | Borrador creado al enviar; `xml_content` ya existe |

Ningún modelo nuevo genera DDL: la migración 0020 crea las tablas con el SQL de `backend/sql/0020_comprobantes_recibidos.sql`.

#### Tabla `comprobantes_recibidos`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `id` | int PK | sí | identity | |
| `empresa_id` | int FK `empresas.id` | sí | | Tenant |
| `punto_emision_id` | int FK `puntos_emision.id` | sí | | Punto de la sesión al cargar |
| `tipo_comprobante` | varchar(50) | sí | | "FACTURA" (solo se cargan facturas) |
| `numero_documento` | varchar(20) | sí | formato `###-###-#########` | Serie (establecimiento-punto-secuencial) |
| `fecha_emision` | date | sí | | |
| `fecha_autorizacion` | timestamptz | no | | |
| `numero_autorizacion` | varchar(64) | sí | 49 dígitos (clave de acceso) | |
| `tipo_emision` | varchar(50) | no | | |
| `documento_modificado_tipo` | varchar(50) | no | | Del TXT/XML (modificado) |
| `documento_modificado_numero` | varchar(50) | no | | |
| `numero_interno` | varchar(50) | no | | |
| `codigo_sustento_omision` | varchar(50) | no | | |
| `ruc_emisor` | varchar(13) | sí | | |
| `razon_social_emisor` | varchar(255) | sí | | |
| `direccion_establecimiento` | varchar(500) | no | | |
| `identificacion_receptor` | varchar(13) | sí | | |
| `valor_sin_impuestos` | numeric(12,2) | sí | >= 0 | Recalculado desde ítems |
| `impuestos` | numeric(12,2) | sí | >= 0 | Recalculado desde ítems |
| `importe_total` | numeric(12,2) | sí | >= 0 | |
| `estado` | varchar(20) | sí | CHECK PENDIENTE / PROCESADO / HOMOLOGADO / REGISTRADO | Default PENDIENTE |
| `xml_contenido` | text | no | XML completo | Nulo solo si no se pudo consultar |
| `compra_id` | int FK `compras.id` | no | | Borrador creado al enviar |
| `import_job_id` | int FK `comprobantes_recibidos_import_jobs.id` | no | | Job que lo cargó |
| `creado_por` | int FK `usuarios.id` | sí | | |
| `actualizado_por` | int FK `usuarios.id` | no | | |
| `creado_en` | timestamptz | sí | auto | |
| `actualizado_en` | timestamptz | no | | |

Restricciones e índices:
- UNIQUE `(empresa_id, numero_autorizacion)` (duplicado = misma clave en la empresa).
- Índice `(empresa_id, fecha_emision)` para el listado por defecto y filtros de fecha.
- Índice `(empresa_id, estado)` para el filtro de estado.

#### Tabla `comprobantes_recibidos_items`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `id` | int PK | sí | identity | |
| `comprobante_id` | int FK `comprobantes_recibidos.id` ON DELETE CASCADE | sí | | |
| `numero_linea` | int | no | >= 1 | Orden en el XML |
| `codigo_principal` | varchar(50) | no | | |
| `codigo_auxiliar` | varchar(50) | no | | |
| `descripcion` | varchar(500) | sí | | |
| `cantidad` | numeric(14,6) | sí | > 0 | Precisión del XML |
| `precio_unitario` | numeric(14,6) | sí | >= 0 | |
| `descuento` | numeric(14,2) | sí | >= 0 | Monto |
| `precio_sin_impuesto` | numeric(14,2) | sí | >= 0 | cantidad × precio − descuento |
| `tarifa_iva` | numeric(5,2) | sí | | Porcentaje |
| `impuesto` | numeric(14,2) | sí | >= 0 | |
| `codigo_impuesto` | varchar(10) | no | | Código de impuesto del XML (2 = IVA) |
| `codigo_porcentaje` | varchar(4) | no | | `codigoPorcentaje` del SRI |
| `detalles_adicionales` | JSON | no | lista de `{nombre, valor}` | |
| `producto_id` | int FK `productos.id` | no | | Homologación (producto) |
| `servicio_id` | int FK `servicios.id` | no | | Homologación (servicio) |
| `creado_en` | timestamptz | sí | auto | |

Restricciones: CHECK `producto_id` y `servicio_id` no ambos no nulos. Índice `(comprobante_id)`. Ítem homologado = `producto_id IS NOT NULL OR servicio_id IS NOT NULL`.

#### Tabla `comprobantes_recibidos_import_jobs`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `id` | int PK | sí | identity | |
| `empresa_id` | int FK | sí | | Tenant |
| `punto_emision_id` | int FK | sí | | Punto del usuario |
| `nombre_archivo` | varchar(255) | sí | | |
| `estado` | varchar(20) | sí | CHECK PENDIENTE / EN_CURSO / COMPLETADO | |
| `total_lineas` | int | sí | >= 0 | |
| `cargados` | int | sí | >= 0 | |
| `omitidos` | int | sí | >= 0 | |
| `errores` | int | sí | >= 0 | |
| `creado_por` | int FK `usuarios.id` | sí | | |
| `creado_en` | timestamptz | sí | auto | |
| `finalizado_en` | timestamptz | no | | |

Índice `(empresa_id, estado)`. Un solo job PENDIENTE o EN_CURSO por empresa (control en la aplicación con el runner en memoria, como disar).

#### Tabla `comprobantes_recibidos_import_job_lineas`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `id` | int PK | sí | identity | |
| `job_id` | int FK jobs ON DELETE CASCADE | sí | | |
| `clave_acceso` | varchar(49) | sí | 49 dígitos | |
| `tipo_comprobante` | varchar(50) | no | | Leído del TXT |
| `estado` | varchar(20) | sí | CHECK PENDIENTE / CREADO / OMITIDO / ERROR | |
| `motivo` | varchar(500) | no | mayúscula inicial | |
| `comprobante_id` | int FK `comprobantes_recibidos.id` ON DELETE SET NULL | no | | Comprobante creado |

Índice `(job_id, estado)`.

#### Tabla `comprobantes_recibidos_eventos`
| Campo | Tipo | Obligatorio | Validación | Descripción |
|-------|------|-------------|------------|-------------|
| `id` | int PK | sí | identity | |
| `empresa_id` | int | sí | | Tenant |
| `comprobante_id` | int | no | sin FK (sobrevive al borrado) | |
| `numero_autorizacion` | varchar(64) | no | | Referencia para eventos de comprobantes eliminados |
| `accion` | varchar(30) | sí | CHECK en la lista de acciones | |
| `valores_anteriores` | JSON | no | | |
| `valores_nuevos` | JSON | no | | |
| `usuario_id` | int FK `usuarios.id` | sí | | |
| `creado_en` | timestamptz | sí | auto | |

Índice `(empresa_id, creado_en)`.

Acciones (valores de `accion`): `CARGAR`, `HOMOLOGAR`, `DESHACER_HOMOLOGACION`, `REGISTRAR_PROVEEDOR`, `ELIMINAR`, `ENVIAR_COMPRAS`, `RECONSULTAR_XML`.

#### Tablas existentes que se usan (sin cambios de esquema)
- `codigos_producto_proveedor` (0012): `empresa_id`, `punto_emision_id`, `proveedor_id`, `codigo_proveedor`, `producto_id`, `servicio_id`. UNIQUE `(empresa_id, punto_emision_id, proveedor_id, codigo_proveedor)`; CHECK de exactamente un destino.
- `productos_proveedores`: UNIQUE `(producto_id, proveedor_id)`, `precio_compra numeric(10,2)`, `es_principal`, `creado_en`, `actualizado_en`. Mismo patrón de upsert que `actualizar_precios_compra` de compras.
- `proveedores`: UNIQUE por punto de `identificacion` (empresa + punto + identificacion).

#### Mapeo de IVA (`codigoPorcentaje` → tipo de IVA de injoe)
Enum de injoe `TipoImpuesto`: `0`, `5`, `15`, `no_objeto`, `exento_iva`.

| codigoPorcentaje SRI | Tarifa | Tipo de IVA injoe |
|----------------------|--------|-------------------|
| 0 | 0 % | `0` |
| 4 | 15 % | `15` |
| 5 | 5 % | `5` |
| 6 | No objeto | `no_objeto` |
| 7 | Exento | `exento_iva` |
| 2, 3, 8, 10 | 12 %, 14 %, 8 %, 13 % | sin equivalente (ver CRITERIO-5.8 y regla 8) |

Fallback sin código (datos legados): por tarifa 15 → `15`, 5 → `5`, otro → `0`.

### Migración

- Archivo: `backend/alembic/versions/0020_comprobantes_recibidos.py`, `revision = "0020"`, `down_revision = "0019"` (head actual `0019_proveedor_retenciones_ubicacion`).
- SQL: `backend/sql/0020_comprobantes_recibidos.sql`. Se ejecuta con `op.execute(sql_path.read_text(...))` igual que `0012`.
- `downgrade()`: elimina en orden inverso: eventos, líneas, jobs, items, cabecera. No toca `codigos_producto_proveedor`, `productos_proveedores`, `compras`.
- Sin backfill (no hay datos legados).
- Activar entorno antes: `source .venv/bin/activate` (desde la raíz de injoe; AGENTS.md).

### API Endpoints

Prefijo: `/api/v1/comprobantes-recibidos` (`settings.API_V1_STR` + `/comprobantes-recibidos`). Router en `backend/app/modules/comprobantes_recibidos/presentation/api/router.py`, registrado en `backend/app/main.py`.

Reglas generales:
- Autenticación: JWT. Tenant con `get_tenant` (reutilizar la dependencia de `compras/presentation/api/dependencies.py`; no duplicar). Sin códigos de permiso.
- Campos JSON en snake_case, en español. Importes como string decimal (`"15.00"`). Fechas `YYYY-MM-DD`; datetimes ISO 8601 con zona.
- Respuestas sin envoltorio `data`/`message` (igual que disar). Ver decisión 9.
- Rutas estáticas antes de `/{comprobante_id}`.
- Errores de dominio: `{"detail": "<mensaje>"}`, mensaje con mayúscula inicial. En lotes de homologación, además `"fila": <índice 0-based>`.
- Errores de validación de Pydantic: 422 (formato FastAPI).
- 401 sin token. 404 cuando no existe en la empresa.

#### Enums
- `estado` (comprobante): `PENDIENTE`, `PROCESADO`, `HOMOLOGADO`, `REGISTRADO`.
- `estado` (job): `PENDIENTE`, `EN_CURSO`, `COMPLETADO`.
- `estado` (línea de job): `PENDIENTE`, `CREADO`, `OMITIDO`, `ERROR`.
- `estado` (resultado de carga XML/clave): `CREADO`, `OMITIDO`, `ERROR`.
- `modo` (homologación): `producto_nuevo`, `producto_existente`, `servicio`.
- `tipo_impuesto` (producto nuevo): `0`, `5`, `15`, `no_objeto`, `exento_iva`.
- `tipo_persona`: `PERSONA_NATURAL`, `PERSONA_JURIDICA`.
- `accion` (evento): ver tabla de eventos.

#### Endpoints (17)

| # | Método | Ruta | Body / Query | Respuesta (código) |
|---|--------|------|--------------|--------------------|
| 1 | GET | `/` | Query: `fecha_desde` (date), `fecha_hasta` (date), `estado` (enum comprobante), `q` (máx. 100), `page` (≥1, def. 1), `size` (1–200, def. 50) | 200 `ListaComprobantesOut` |
| 2 | POST | `/importar/txt` | multipart `file` (.txt, máx. 2 MB) | 202 `{id}` · 409 "Ya hay una carga en curso" · 422 |
| 3 | POST | `/importar/xml` | multipart `files[]` (1–20 archivos, máx. 2 MB c/u) | 201 `ResultadosCargaOut` · 422 "Máximo 20 archivos XML por solicitud" |
| 4 | POST | `/importar/clave-acceso` | JSON `ClaveAccesoIn` (1–50 claves) | 201 `ResultadosCargaOut` (una fila por clave) · 422 |
| 5 | GET | `/jobs-importacion` | — | 200 `JobImportacionOut[]` (jobs PENDIENTE o EN_CURSO de la empresa) |
| 6 | GET | `/jobs-importacion/{job_id}` | — | 200 `JobImportacionOut` · 404 "Job de carga no encontrado" |
| 7 | POST | `/jobs-importacion/{job_id}/reintentar-fallidos` | — | 202 `{id}` · 404 · 409 "Ya hay una carga en curso" |
| 8 | GET | `/proveedores-no-registrados` | — | 200 `EmisorNoRegistradoOut[]` |
| 9 | POST | `/proveedores/registro-lote` | JSON `RegistroProveedoresIn` (1–200 filas) | 201 `RegistroProveedoresOut` · 422 |
| 10 | POST | `/enviar-compras` | JSON `EnviarComprasIn` (`comprobante_ids`, 1–200) | 200 `EnviarComprasOut` · 422 |
| 11 | GET | `/eventos` | Query: `fecha_desde`, `fecha_hasta`, `page`, `size` | 200 `EventosOut` |
| 12 | POST | `/homologaciones/lote` | JSON `HomologacionLoteIn` (`items`, 1–500), todo o nada | 200 `{actualizados: n}` · 404 · 409 · 422 (con `fila`) |
| 13 | GET | `/{comprobante_id}` | — | 200 `ComprobanteDetalleOut` · 404 "Comprobante no encontrado" |
| 14 | DELETE | `/{comprobante_id}` | — | 204 · 404 · 409 "Solo se pueden eliminar comprobantes pendientes" |
| 15 | POST | `/{comprobante_id}/reconsultar-xml` | — | 200 `ComprobanteDetalleOut` · 404 · 409 "El XML del SRI no corresponde a este comprobante" · 502 "No se pudo consultar el SRI" |
| 16 | PUT | `/{comprobante_id}/items/{item_id}/homologacion` | JSON `HomologacionIn` | 200 `ComprobanteDetalleOut` · 404 "Ítem no encontrado" · 409 "El comprobante ya fue enviado a Compras" · 422 "La homologación no es válida" |
| 17 | DELETE | `/{comprobante_id}/items/{item_id}/homologacion` | — | 204 · 404 · 409 |

Notas por endpoint:
- **1**: orden por `fecha_emision` desc, luego `id` desc. `q` busca en `numero_documento`, `ruc_emisor`, `razon_social_emisor` y `numero_autorizacion` (ILIKE).
- **2**: la respuesta 202 llega antes de procesar. El job se crea en el mismo request; el worker corre en segundo plano (tarea asyncio). La cuenta de 409 se toma al empezar.
- **3**: cada archivo se valida y procesa de forma aislada (un error no corta el lote). XML inválido = ERROR por archivo con 201 (no 422). Archivo > 2 MB = ERROR por archivo con "El archivo supera el tamaño máximo de 2 MB".
- **4**: clave con formato inválido = ERROR por clave con "La clave de acceso debe tener 49 dígitos" dentro del 201. Clave existente = OMITIDO "Ya creada" (sin consulta al SRI).
- **9**: resultado por fila: `clave` es la identificación de la fila.
- **10**: resultado por comprobante: `id`, `ok`, `motivo`. Motivos: "El proveedor no está registrado", "Todos los ítems deben estar homologados", "Ya enviado a Compras", "La tarifa de IVA del ítem no es compatible con compras", "No hay tipo de crédito de contado activo para compras" (decisión 1).
- **12**: `items[]` con `comprobante_id`, `item_id`, `modo` y, según modo, `producto` / `producto_id` / `servicio_id`. Todo o nada: si una fila falla, ninguna se guarda; el error trae `fila`.
- **16**: si `modo = producto_nuevo`, `producto` es obligatorio (422 si falta). `producto_id` o `servicio_id` obligatorio según modo.
- **15**: consulta el SRI con `numero_autorizacion`; si el XML recibido no corresponde a la clave, 409 y no se cambia nada.

#### Esquemas JSON

**ListaComprobantesOut**
```json
{ "items": [ComprobanteListaItem], "total": 0, "page": 1, "size": 50 }
```

**ComprobanteListaItem**
| Campo | Tipo | Nulo | Descripción |
|-------|------|------|-------------|
| `id` | int | no | |
| `numero_documento` | string | no | |
| `tipo_compra` | string | sí | Decisión 5: null en esta fase |
| `fecha_emision` | date | no | |
| `ruc_emisor` | string | no | |
| `razon_social_emisor` | string | no | |
| `proveedor_id` | int | sí | Proveedor del punto que coincide con `ruc_emisor` |
| `es_proveedor` | bool | no | `proveedor_id != null` |
| `identificacion_receptor` | string | no | |
| `numero_autorizacion` | string | no | |
| `importe_total` | string (decimal) | no | |
| `homologados` | int | no | Ítems con producto o servicio |
| `total_items` | int | no | |
| `estado` | enum comprobante | no | |
| `compra_id` | int | sí | |
| `tiene_xml` | bool | no | `xml_contenido != null` |

**ComprobanteDetalleOut** = `ComprobanteListaItem` más:
| Campo | Tipo | Nulo |
|-------|------|------|
| `direccion_establecimiento` | string | sí |
| `valor_sin_impuestos` | string (decimal) | no |
| `impuestos` | string (decimal) | no |
| `creado_por_nombre` | string | sí |
| `items` | `ComprobanteItemOut[]` | no |

**ComprobanteItemOut**
| Campo | Tipo | Nulo |
|-------|------|------|
| `id` | int | no |
| `numero_linea` | int | sí |
| `codigo_principal` | string | sí |
| `codigo_auxiliar` | string | sí |
| `descripcion` | string | no |
| `cantidad` | string (decimal) | no |
| `precio_unitario` | string (decimal) | no |
| `descuento` | string (decimal) | no |
| `precio_sin_impuesto` | string (decimal) | no |
| `tarifa_iva` | string (decimal) | no |
| `impuesto` | string (decimal) | no |
| `codigo_impuesto` | string | sí |
| `codigo_porcentaje` | string | sí |
| `detalles_adicionales` | `[{nombre: string, valor: string}]` | no (lista vacía) |
| `homologado` | bool | no |
| `producto_id` | int | sí |
| `producto_nombre` | string | sí |
| `producto_codigo` | string | sí |
| `servicio_id` | int | sí |
| `servicio_nombre` | string | sí |
| `servicio_codigo` | string | sí |

**ResultadosCargaOut**
```json
{ "resultados": [ { "referencia": "string", "estado": "CREADO | OMITIDO | ERROR", "motivo": "string | null", "id": 0 } ] }
```
`referencia` = nombre de archivo (XML) o clave (clave de acceso). `id` = id del comprobante creado o null.

**ClaveAccesoIn**
```json
{ "claves_acceso": ["string (máx. 49)"] }
```
1–50 elementos. Se recortan espacios antes de validar.

**JobImportacionOut**
| Campo | Tipo | Nulo |
|-------|------|------|
| `id` | int | no |
| `nombre_archivo` | string | no |
| `estado` | enum job | no |
| `total` | int | no |
| `procesados` | int | no | (cargados + omitidos + errores) |
| `cargados` | int | no |
| `omitidos` | int | no |
| `errores` | int | no |
| `creado_en` | datetime | no |
| `finalizado_en` | datetime | sí |
| `lineas_error` | `[{id, clave_acceso, estado, motivo, tipo_comprobante}]` | no |

`lineas_error` trae las líneas ERROR del job (`GET /{job_id}`); en el listado de jobs va vacío.

**EmisorNoRegistradoOut**
```json
{ "identificacion": "string", "tipo_identificacion": "RUC | CEDULA | PASAPORTE", "razon_social": "string", "direccion": "string | null", "cantidad_comprobantes": 0 }
```
`tipo_identificacion` por longitud: 13 → RUC, 10 → CEDULA, otro → PASAPORTE.

**RegistroProveedoresIn**
```json
{ "proveedores": [
  {
    "identificacion": "string (10–13)",
    "tipo_persona": "PERSONA_NATURAL | PERSONA_JURIDICA",
    "nombres": "string (2–255)",
    "razon_social": "string | null (máx. 255)",
    "direccion": "string | null (máx. 500)",
    "telefono": "string | null (máx. 20)",
    "correo": "string | null (máx. 255)",
    "grupo_proveedor_id": 0,
    "activo": true
  }
] }
```
1–200 elementos. Prellenado en frontend: `tipo_persona` = PERSONA_JURIDICA si la identificación tiene 13 dígitos, PERSONA_NATURAL si tiene 10. `nombres` = razón social del XML. `grupo_proveedor_id` puede ser null.

**RegistroProveedoresOut** (201)
```json
{ "resultados": [ { "clave": "identificación", "ok": true, "motivo": "string | null" } ] }
```

**EnviarComprasIn**
```json
{ "comprobante_ids": [0] }
```
1–200 elementos.

**EnviarComprasOut** (200)
```json
{ "resultados": [ { "id": 0, "ok": true, "motivo": "string | null" } ] }
```

**EventosOut**
```json
{ "items": [ {
    "id": 0,
    "comprobante_id": 0,
    "numero_autorizacion": "string | null",
    "accion": "CARGAR | HOMOLOGAR | DESHACER_HOMOLOGACION | REGISTRAR_PROVEEDOR | ELIMINAR | ENVIAR_COMPRAS | RECONSULTAR_XML",
    "usuario_nombre": "string | null",
    "creado_en": "datetime",
    "valores_anteriores": {},
    "valores_nuevos": {}
} ], "total": 0, "page": 1, "size": 50 }
```

**HomologacionIn** (cuerpo de PUT y de cada ítem del lote)
```json
{
  "modo": "producto_nuevo | producto_existente | servicio",
  "producto": { "...ProductoNuevoIn..." },
  "producto_id": 0,
  "servicio_id": 0
}
```
`producto` solo con `producto_nuevo`. `producto_id` solo con `producto_existente`. `servicio_id` solo con `servicio`. Otros campos se ignoran.

**ProductoNuevoIn**
| Campo | Tipo | Obligatorio | Validación |
|-------|------|-------------|------------|
| `codigo` | string | sí | 1–20 (prellenado con código principal o código de línea) |
| `nombre` | string | sí | 1–255 (prellenado con descripción del XML) |
| `descripcion` | string | no | máx. 2000 |
| `codigo_barras` | string | no | máx. 50 |
| `categoria_id` | int | sí | categoría de inventario existente |
| `unidad_medida` | string | no | máx. 20, default `UN` |
| `precio_venta` | decimal | no | >= 0, 2 decimales, default 0 |
| `tipo_impuesto` | enum | no | default según mapeo de IVA del ítem |
| `aplica_iva` | bool | no | default según tarifa del ítem (true si > 0) |
| `activo` | bool | no | default true |

**HomologacionLoteIn**
```json
{ "items": [ { "comprobante_id": 0, "item_id": 0, "modo": "...", "producto": {}, "producto_id": 0, "servicio_id": 0 } ] }
```
1–500 elementos.

**Respuesta de homologación (PUT, 200)**: `ComprobanteDetalleOut`.
**Respuesta de lote (200)**: `{ "actualizados": n }`.

#### Lista de errores de dominio (mensaje exacto, HTTP)
| Mensaje | HTTP |
|---------|------|
| El archivo no es un TXT de comprobantes recibidos del SRI | 422 |
| El archivo supera el tamaño máximo de 2 MB | 422 |
| El XML no es una factura válida | ERROR en línea (201) |
| La clave de acceso debe tener 49 dígitos | ERROR en línea (201) |
| Máximo 20 archivos XML por solicitud | 422 |
| Ya hay una carga en curso | 409 |
| Job de carga no encontrado | 404 |
| Comprobante no encontrado | 404 |
| Ítem no encontrado | 404 |
| El comprobante ya fue enviado a Compras | 409 |
| Solo se pueden eliminar comprobantes pendientes | 409 |
| El XML del SRI no corresponde a este comprobante | 409 |
| No se pudo consultar el SRI | 502 |
| Todos los ítems deben estar homologados | ERROR en línea (envío) |
| El proveedor no está registrado | ERROR en línea (envío) |
| La tarifa de IVA del ítem no es compatible con compras | ERROR en línea (envío) |
| Ya enviado a Compras | ERROR en línea (envío, omitido) |
| La homologación no es válida | 422 |
| Receptor no corresponde a la empresa | ERROR en línea (carga) |
| Tipo de comprobante no soportado | OMITIDO en línea (carga TXT) |
| Ya creada | OMITIDO en línea (carga) |

Mapeo: `presentation/api/errors.py` con un handler para `ComprobanteRecibidoError` (campo `status_code` y `mensaje`).

### Diseño Frontend

Módulo: `frontend/src/modules/comprobantes-recibidos/` con la estructura de disar (domain, hooks, infrastructure, presentation/{sections, drawers, modals}).
Ruta: `frontend/src/app/(protegido)/comprobantes-recibidos/page.tsx` con `dynamic(..., { ssr: false })` igual que `compras`.
Menú: `frontend/src/shared/components/layout/navegacion.ts`, sección **Compras**, opción "Comprobantes recibidos".
Cliente HTTP: `httpClient` de `frontend/src/shared/infrastructure/http/http-client.ts` (no `apiClient`).
Permisos: `can()` es stub en injoe; no se agregan códigos.

Componentes de shared de injoe (equivalencias con disar):
| Disar | Injoe |
|-------|-------|
| `AppDrawer` | `shared/components/app-drawer.tsx` |
| `AppModal` | `shared/components/app-modal.tsx` |
| tabla | `shared/components/data-table/` (`DataTable`) |
| `AppButton` | `shared/components/app-button.tsx` |
| `AsyncSelect` | `shared/components/async-select.tsx` |
| `ConfirmDialog` | `shared/components/app-confirm-dialog.tsx` (verificar equivalencia al implementar) |
| Tabs | MUI `Tabs` |
| Chip de proveedor / teléfono | `shared/components/whatsapp-link.tsx` ya existe |

Página: `(protegido)/comprobantes-recibidos/page.tsx`, pestañas **Comprobantes** y **Auditoría**.
Toolbar de Comprobantes: **Cargar TXT**, **Cargar XML**, **Clave de acceso**, **Proveedores**, **Enviar a compras** (habilitado con selección).
Panel de progreso del job (`ImportProgressPanel`) visible mientras haya un job PENDIENTE o EN_CURSO.

#### Tabla de comprobantes (columnas, en este orden)
| Columna (encabezado) | Campo | Render |
|----------------------|-------|--------|
| SELECCIÓN | casilla | solo filas que pueden enviarse o seleccionarse |
| N° DOCUMENTO | `numero_documento` | texto |
| TIPO COMPRA | `tipo_compra` | texto o "—" (decisión 5) |
| RUC EMISOR | `ruc_emisor` | chip rojo si `es_proveedor = false`, azul si `true`; clic en rojo abre registro individual (HU-08) |
| RAZÓN SOCIAL | `razon_social_emisor` | MAYÚSCULAS (dato del usuario) |
| IDENTIFICACIÓN RECEPTOR | `identificacion_receptor` | texto |
| N° AUTORIZACIÓN | `numero_autorizacion` | enlace que abre el drawer |
| IMPORTE TOTAL | `importe_total` | formato de dinero de compras |
| HOMOLOGADOS | `homologados` / `total_items` | "X/Y" |
| ESTADO | `estado` | chip con texto en formato oración: "Pendiente", "Procesado", "Homologado", "Registrado" |
| ACCIONES | — | Eliminar (solo si PENDIENTE), con confirmación |

Filtros: fecha desde, fecha hasta, estado y búsqueda libre `q`. Paginación de 50 (máximo 200).

#### Drawer de detalle (`ComprobanteDetailDrawer`)
- Cabecera con datos del comprobante (en MAYÚSCULAS los datos del usuario).
- Bloque proveedor: chip, botón REGISTRAR PROVEEDOR si falta, enlace al proveedor si está registrado.
- Totales: valor sin impuestos, impuestos, importe total.
- Pestañas **Ítems** y **Homologados**.
- Pestaña Ítems: tabla con columnas CÓDIGO PRINCIPAL, CÓDIGO AUXILIAR, DESCRIPCIÓN, CANTIDAD, PRECIO UNITARIO, DESCUENTO, PRECIO SIN IMPUESTO, TARIFA IVA, IVA, CÓDIGO IMPUESTO, DETALLES ADICIONALES y HOMOLOGACIÓN (chip Homologado y acciones). Casillas para selección, botón HOMOLOGAR (lote), botón DESHACER.
- Pestaña Homologados: ítems agrupados en PRODUCTOS y SERVICIOS.
- Botón "Volver a consultar XML" solo si `tiene_xml = false`.
- Acciones de homologación y deshacer dentro del drawer (regla AGENTS.md).

#### Modales
| Componente | Archivo | Props | Descripción |
|------------|---------|-------|-------------|
| `HomologarItemModal` | `presentation/modals/homologar-item-modal.tsx` | `item, onSubmit, onClose` | Tres modos: producto nuevo (formulario de producto de inventario con valores del XML; categoría obligatoria), producto existente (`AsyncSelect`), servicio |
| `HomologarBatchModal` | `presentation/modals/homologar-batch-modal.tsx` | `items, onSubmit` | Una fila por ítem; "Aplicar a todos" copia la elección; todo o nada |
| `ProveedoresBatchModal` | `presentation/modals/proveedores-batch-modal.tsx` | `emisores, onSubmit` | Una fila por RUC rojo, prellenada, desmarcable; campos de `proveedor-form-modal` de injoe |
| `ProveedorRegistroModal` | `presentation/modals/proveedor-registro-modal.tsx` | `ruc, onSubmit` | Registro individual |
| `EnviarComprasConfirm` | `presentation/modals/enviar-compras-confirm.tsx` | `cantidad, onConfirm` | Confirmación |
| `ImportTxtModal` / `ImportXmlModal` / `ClaveAccesoModal` | `presentation/modals/*` | | Carga de archivos y claves |
| `EliminarComprobanteConfirm` | `presentation/modals/eliminar-comprobante-confirm.tsx` | `onConfirm` | Confirmación de borrado |

Campos de clave de acceso: textarea, una clave por línea, validación de 49 dígitos en cliente.

#### Pestaña Auditoría
Tabla con ACCIÓN, COMPROBANTE (N° AUTORIZACIÓN), USUARIO, FECHA, y filtro de fecha desde/hasta. Mismo estilo que la pestaña Auditoría de Cobros.

#### Hooks y servicios
| Hook | Archivo | Descripción |
|------|---------|-------------|
| `useComprobantes` | `hooks/use-comprobantes.ts` | Listado con filtros |
| `useComprobanteDetail` | `hooks/use-comprobante-detail.ts` | Detalle |
| `useImportJob` | `hooks/use-import-job.ts` | Polling con `refetchInterval` de 2000 ms mientras el job no esté COMPLETADO |
| `useHomologacion` | `hooks/use-homologacion.ts` | `homologar`, `lote`, `deshacer`; invalida `["comprobantes-recibidos"]`, `["productos"]`, `["proveedores"]` |
| `useEnviarCompras` | `hooks/use-enviar-compras.ts` | Invalida `["comprobantes-recibidos"]` y `["compras"]` |
| `useEventos` | `hooks/use-eventos.ts` | Auditoría |

Servicio `infrastructure/comprobantes-api.ts` (usa `httpClient`):
| Función | Método y ruta |
|---------|---------------|
| `listarComprobantes(filtros)` | GET `/api/v1/comprobantes-recibidos/` |
| `obtenerComprobante(id)` | GET `/api/v1/comprobantes-recibidos/{id}` |
| `importarTxt(file)` | POST `/api/v1/comprobantes-recibidos/importar/txt` |
| `importarXml(files)` | POST `/api/v1/comprobantes-recibidos/importar/xml` |
| `importarClaves(claves)` | POST `/api/v1/comprobantes-recibidos/importar/clave-acceso` |
| `listarJobs()` | GET `/api/v1/comprobantes-recibidos/jobs-importacion` |
| `obtenerJob(jobId)` | GET `/api/v1/comprobantes-recibidos/jobs-importacion/{job_id}` |
| `reintentarFallidos(jobId)` | POST `/api/v1/comprobantes-recibidos/jobs-importacion/{job_id}/reintentar-fallidos` |
| `listarEmisoresNoRegistrados()` | GET `/api/v1/comprobantes-recibidos/proveedores-no-registrados` |
| `registrarProveedoresLote(filas)` | POST `/api/v1/comprobantes-recibidos/proveedores/registro-lote` |
| `enviarCompras(ids)` | POST `/api/v1/comprobantes-recibidos/enviar-compras` |
| `listarEventos(filtros)` | GET `/api/v1/comprobantes-recibidos/eventos` |
| `homologarLote(items)` | POST `/api/v1/comprobantes-recibidos/homologaciones/lote` |
| `homologarItem(id, itemId, body)` | PUT `/api/v1/comprobantes-recibidos/{id}/items/{item_id}/homologacion` |
| `deshacerHomologacion(id, itemId)` | DELETE `/api/v1/comprobantes-recibidos/{id}/items/{item_id}/homologacion` |
| `eliminarComprobante(id)` | DELETE `/api/v1/comprobantes-recibidos/{id}` |
| `reconsultarXml(id)` | POST `/api/v1/comprobantes-recibidos/{id}/reconsultar-xml` |

Los nombres de funciones en TypeScript pueden ajustarse a la convención del módulo; las rutas y los campos son el contrato.

### Notas de Implementación

**Carga TXT (job).**
- Job con estado PENDIENTE al crearse. Al arrancar el worker pasa a EN_CURSO.
- Concurrencia de 4 consultas al SRI (semáforo asyncio).
- Por línea: tipo distinto de FACTURA → OMITIDO; clave ya existente en la empresa → OMITIDO "Ya creada"; si no, consulta SRI, parsea el XML y crea el comprobante. Error de SRI → ERROR "No se pudo consultar el SRI". Receptor no corresponde → ERROR.
- Al terminar: COMPLETADO con contadores y `finalizado_en`.
- Reanudación en el lifespan de `backend/app/main.py`: jobs PENDIENTE o EN_CURSO se reanudan procesando solo líneas PENDIENTE.
- Reintentar fallidos: líneas ERROR pasan a PENDIENTE, el job vuelve a PENDIENTE y se lanza de nuevo.

**Parser XML.** Se reusa `leer_xml` de `backend/app/modules/compras/domain/importacion.py` (seguro, `_verificar_seguro`). Se extiende `LineaImportada` y `DatosComprobante` con lo que la tabla pide y falte: `codigo_auxiliar`, `detalles_adicionales`, `codigo_impuesto` y `codigo_porcentaje` por línea, `numero_linea`. Hay que confirmar qué ya trae `leer_xml` al implementar. Cambios aditivos: compras no debe cambiar su comportamiento. No se agrega defusedxml.

**Cliente SRI.** Port de `sri_authorization_client.py` de disar a `backend/app/modules/comprobantes_recibidos/infrastructure/sri_authorization_client.py`, con httpx (ya en requirements). Config nueva en `backend/app/core/config.py`: `SRI_AUTHORIZATION_URL` (default: `https://cel.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline`), timeout 15 s. Cualquier fallo devuelve None (el caller decide el motivo).

**Homologación (`HomologacionService`).**
1. Valida que el comprobante no esté REGISTRADO (409) y que el ítem pertenezca al comprobante (404).
2. Modo `producto_nuevo`: crea el producto con el caso de uso de inventario de injoe (`inventario`), con `codigo`, `nombre`, `categoria_id` y el resto de `ProductoNuevoIn`. Si falla, todo se revierte.
3. Modo `producto_existente`: valida que `producto_id` exista en el punto.
4. Modo `servicio`: valida `servicio_id` en el punto.
5. Graba `producto_id` o `servicio_id` en el ítem (uno solo; el otro queda nulo).
6. Si hay proveedor registrado y código principal: upsert en `codigos_producto_proveedor`.
7. Si es producto, hay proveedor y precio sin impuesto > 0: upsert en `productos_proveedores.precio_compra` (CRITERIO-12.1).
8. Recalcula `estado` (regla 1) y guarda evento HOMOLOGAR con valores anteriores y nuevos.

Deshacer: quita producto_id y servicio_id; no borra código ni precio (CRITERIO-12.3); recalcula estado; evento DESHACER_HOMOLOGACION.

Lote: valida todas las filas primero; si una falla, responde 422 con `fila` y no guarda ninguna (regla 10). Si todas pasan, guarda en una sola transacción.

**Envío a Compras (`EnviarComprasService`).**
- Por comprobante, en su propia transacción:
  1. Si REGISTRADO → omitido "Ya enviado a Compras".
  2. Si no HOMOLOGADO → "Todos los ítems deben estar homologados".
  3. Si `ruc_emisor` no es proveedor del punto → "El proveedor no está registrado".
  4. Si algún ítem tiene IVA sin equivalente → "La tarifa de IVA del ítem no es compatible con compras".
  5. Crea el borrador con `CrearBorradorCompraUseCase` de compras (`compras/application/use_cases/compras.py`), con `CompraEntrada`: `numero_documento`, `proveedor_id`, `fecha_emision`, `items` (producto_id o servicio_id, codigo, descripcion, cantidad redondeada a 2, precio_unitario sin impuesto redondeado a 2, `descuento_porcentaje` calculado desde el descuento del XML, `tipo_impuesto` mapeado), `tipo_credito_id` (decisión 1), `numero_autorizacion`, `fecha_autorizacion_sri`, `notas` (opcional).
  6. Fija `xml_contenido` en `compras.xml_content` con `ImportacionRepository.fijar_xml` (o su equivalente).
  7. Guarda `compra_id` y estado REGISTRADO; evento ENVIAR_COMPRAS.
- No se crea compra con bodega (`bodega_id` nulo); el ingreso a inventario sigue siendo la acción propia de compras.
- `compras/public.py` hoy solo expone lectura. Para crear el borrador se usa el caso de uso de compras desde el módulo nuevo (dependencia hacia `compras/application`, no hacia repositorios). Si el equipo prefiere un punto público de creación, es un cambio en `compras/public.py` (decisión 6).

**Compra de contado (decisión 1).** Ver sección 4, decisión 1.

**Memoria de códigos.** `codigos_producto_proveedor` tiene UNIQUE `(empresa_id, punto_emision_id, proveedor_id, codigo_proveedor)`. El upsert usa esa clave. El CHECK exige un destino: producto o servicio, nunca ambos.

**Precios.** `productos_proveedores` tiene una fila por (producto, proveedor). El upsert es el mismo que `actualizar_precios_compra` de compras (update y, si no hay filas, insert con `es_principal = false`).

**Seguridad.** Todos los endpoints validan JWT y filtran por `empresa_id`. Los importes del backend se recalculan. Lectura del XML desde el SRI con URL de configuración, nunca del usuario. El rate limit de disar no se porta (injoe no tiene limitador global); ver decisión 8.

**Frontend: formato de dinero y fecha.** Los formatos son los de compras de injoe (`money-input`, formateadores de fecha y moneda). Fechas en el formato de la UI de compras.

---

## 3. LISTA DE TAREAS

> Checklist accionable. Marcar cada ítem (`[x]`) al completarlo.

### Backend

#### Implementación
- [ ] Migración `0020_comprobantes_recibidos` (down_revision `0019`) con `backend/sql/0020_comprobantes_recibidos.sql`: tablas `comprobantes_recibidos`, `comprobantes_recibidos_items`, `comprobantes_recibidos_import_jobs`, `comprobantes_recibidos_import_job_lineas`, `comprobantes_recibidos_eventos`, con CHECK, índices y UNIQUE de la sección 2.
- [ ] Modelos SQLAlchemy en `backend/app/modules/comprobantes_recibidos/infrastructure/persistence/models.py` (sin DDL).
- [ ] Config `SRI_AUTHORIZATION_URL` y timeout 15 s en `backend/app/core/config.py`.
- [ ] Cliente SRI en `infrastructure/sri_authorization_client.py` (port de disar).
- [ ] Extender `leer_xml` / `LineaImportada` (código auxiliar, detalles adicionales, código de impuesto, codigoPorcentaje, número de línea) sin cambiar el comportamiento de compras.
- [ ] Parser TXT (cabecera de 12 columnas, dd/mm/yyyy, decimales, 2 MB, solo facturas).
- [ ] Job TXT con tarea asyncio, semáforo 4, reanudación en lifespan y reintento de fallidos.
- [ ] Casos de uso de carga XML y por clave con reglas de duplicado, receptor y memoria de códigos.
- [ ] Listado, detalle, filtros y tenant.
- [ ] Homologación individual, lote (todo o nada), deshacer; creación de producto vía inventario; upsert de `codigos_producto_proveedor` y `productos_proveedores.precio_compra`.
- [ ] Registro de proveedores en lote e individual vía casos de uso de proveedores de injoe.
- [ ] Reconsulta de XML y borrado en PENDIENTE.
- [ ] Envío a Compras: borrador por comprobante con `CrearBorradorCompraUseCase`, `fijar_xml`, enlace `compra_id`.
- [ ] Eventos de auditoría en cada acción y endpoint `/eventos`.
- [ ] Router en `backend/app/main.py` con prefijo `/api/v1`; reanudación de jobs en el lifespan.
- [ ] Errores de dominio en `presentation/api/errors.py`.

#### Pruebas backend (`backend/tests/comprobantes_recibidos/`)
- [ ] `test_parser_txt_fixture` con fixture de `tests/fixtures` (copia del TXT de ejemplo, no ruta del usuario).
- [ ] `test_parser_txt_rejects_invalid_header_and_size`.
- [ ] `test_job_skips_non_factura_and_duplicates`.
- [ ] `test_job_error_line_does_not_stop_job`.
- [ ] `test_job_concurrency_limit_is_4`.
- [ ] `test_job_resumes_only_pending_lines`.
- [ ] `test_receptor_mismatch_rejects_voucher`.
- [ ] `test_xml_invalid_returns_error_line_in_201`.
- [ ] `test_access_key_invalid_format_returns_error_line`.
- [ ] `test_homologate_product_upserts_supplier_price`.
- [ ] `test_homologate_service_creates_no_price`.
- [ ] `test_undo_homologation_keeps_price_and_recalculates_status`.
- [ ] `test_homologate_registered_returns_409`.
- [ ] `test_batch_homologation_is_all_or_nothing`.
- [ ] `test_codigos_producto_proveedor_upsert_and_memory`.
- [ ] `test_send_to_purchases_creates_one_draft_per_voucher`.
- [ ] `test_send_without_supplier_rejected`.
- [ ] `test_send_unsupported_tax_rate_rejected`.
- [ ] `test_delete_only_pending`.
- [ ] `test_tenant_isolation_404`.
- [ ] `test_router_post_txt_returns_202`.
- [ ] `test_router_requires_jwt_401`.
- [ ] `test_router_get_list_returns_200`.
- [ ] `test_migration_upgrade_and_downgrade`.
- [ ] `test_leer_xml_regression_compras` (las pruebas existentes de `tests/test_importacion_xml.py` siguen verdes).

### Frontend

#### Implementación
- [ ] `infrastructure/comprobantes-api.ts` con las funciones de la sección 2 (usa `httpClient`).
- [ ] Hooks: `useComprobantes`, `useComprobanteDetail`, `useImportJob`, `useHomologacion`, `useEnviarCompras`, `useEventos`.
- [ ] `ComprobantesTable` (columnas de la sección 2, chips rojo/azul, HOMOLOGADOS X/Y).
- [ ] `ComprobanteDetailDrawer` (pestañas Ítems y Homologados, Volver a consultar XML si aplica).
- [ ] `ImportProgressPanel` con polling de 2 s.
- [ ] Modales: `HomologarItemModal`, `HomologarBatchModal`, `ProveedoresBatchModal`, `ProveedorRegistroModal`, `EnviarComprasConfirm`, `EliminarComprobanteConfirm`, `ImportTxtModal`, `ImportXmlModal`, `ClaveAccesoModal`.
- [ ] Pestaña Auditoría con filtro de fecha.
- [ ] Página `frontend/src/app/(protegido)/comprobantes-recibidos/page.tsx` (dynamic, ssr false) con pestañas Comprobantes / Auditoría.
- [ ] Ítem "Comprobantes recibidos" en la sección Compras de `navegacion.ts`.
- [ ] Textos según AGENTS.md (datos en MAYÚSCULAS, sistema en formato oración, encabezados de tabla en MAYÚSCULAS).

#### Pruebas frontend
- [ ] `[ComprobantesTable] renders HOMOLOGADOS X/Y and red/blue chips`.
- [ ] `[ComprobanteDetailDrawer] shows Items and Homologados tabs`.
- [ ] `[ImportProgressPanel] polls every 2 s until job finishes`.
- [ ] `[HomologarBatchModal] Aplicar a todos copies selection to every row`.
- [ ] `[ProveedoresBatchModal] unchecked rows are not sent`.
- [ ] `useHomologacion invalidates comprobantes-recibidos, productos and proveedores`.

### QA
- [ ] Verificación técnica: `source .venv/bin/activate && cd backend && alembic upgrade head` y `pytest tests/comprobantes_recibidos tests/test_importacion_xml.py -q`.
- [ ] Frontend: `cd frontend && npm run lint` y `npm run build` (sin errores nuevos).
- [ ] Navegador (`injoedev`, `admin@techcorp.com`): cargar un XML de factura, revisar columnas, abrir drawer, homologar un ítem como producto existente y otro como servicio, ver estado HOMOLOGADO, registrar proveedor si falta, enviar a compras y ver la compra en Compras y el evento en Auditoría.
- [ ] Carga TXT con archivo de ejemplo y barra de progreso.
- [ ] Clave de acceso: depende de red hacia el SRI; puede quedar sin verificar si no hay red.
- [ ] Al cierre: preguntar por la auditoría de código (Security Auditor) y hacer el commit con conventional-commits, sin trailers.
- [ ] Actualizar estado de la spec a `IMPLEMENTED`.

---

## 4. DECISIONES ABIERTAS Y DECISIONES TOMADAS

1. **Compra de contado (abierta, propuesta).** Injoe tiene el catálogo `tipos_credito` con un registro sembrado llamado `CONTADO` (cuotas = 1, periodicidad MENSUAL, en `sql/catalogos_semillas_punto.sql`). Compras crea cuotas de CxP en `ProcesarCompra` y, sin `tipo_credito_id`, usa 1 cuota. Propuesta: al enviar, `tipo_credito_id` = id del tipo `CONTADO` activo del punto (búsqueda por nombre, `aplica_compra = true`). `fecha_pago` = nulo; la CxP se genera al procesar la compra con vencimiento en `fecha_emision`. Si no existe `CONTADO` activo en el punto, el envío responde ERROR "No hay tipo de crédito de contado activo para compras". Alternativa descartada: no crear CxP. Requiere decisión de Opus.
2. **Proveedor por punto.** `proveedores` es único por (empresa, punto, identificación). Propuesta: "es proveedor" y el envío resuelven el proveedor del **punto de emisión del comprobante**, igual que `codigos_producto_proveedor`. El listado filtra por empresa y punto de emisión del token (ver decisión 11).
3. **Precio de proveedor sin historial.** injoe guarda una fila por (producto, proveedor) con `precio_compra`. Por eso HU-13 (pestaña Proveedores en Productos) y HU-14 (costo promedio ponderado en facturación y nota de venta) quedan **fuera de alcance**. La homologación actualiza el último precio. Compras ya hace lo mismo al procesar (`actualizar_precios_compra`), así que no hay doble conteo. Requiere confirmación.
4. **Tipos de IVA sin equivalente.** injoe no tiene 12 %, 13 %, 14 % ni 8 %. Propuesta: el ítem se homologa igual, pero el envío a Compras falla con mensaje claro (CRITERIO-5.8). Requiere confirmación.
5. **TIPO COMPRA.** En disar sale del sustento tributario del proveedor. Injoe no tiene ese campo en `proveedores`. Propuesta: la columna existe y muestra "—" (null) en esta fase. Alternativa: agregar sustento a proveedores (fuera de esta spec). Requiere decisión.
6. **Creación de compra.** `compras/public.py` solo expone lectura. Propuesta: el módulo nuevo llama `CrearBorradorCompraUseCase` (application de compras), sin tocar repositorios de compras. Alternativa: agregar un punto público de creación en `compras/public.py`.
7. **Campos de proveedor y producto que injoe no tiene.** Se descartan `is_taxpayer`, `tax_support_id` y `email` obligatorio (de disar) en el registro de proveedores; `has_serials` en productos; `account_id` en ítems. Requiere confirmación.
8. **Rate limit.** disar tiene limitador de escritura; injoe no tiene uno global. Propuesta: no portarlo en esta fase.
9. **Envoltorio de respuesta.** Las respuestas siguen el formato de disar (objeto directo, sin `data`/`message`). Proveedores de injoe usa `data`/`message`. Requiere confirmación de convención.
10. **Precisión de cantidades y precios.** Se guardan con 6 decimales (como trae el XML) en `comprobantes_recibidos_items`; disar usa 2. Al enviar a Compras se redondea a 2, como ya hace la importación de compras. Requiere confirmación.

11. **Alcance por empresa y punto (auditoría de seguridad).** Listado, detalle, eventos, jobs, eliminar, homologar, deshacer, registrar proveedores, enviar y reconsultar filtran por `empresa_id` y `punto_emision_id` del token, igual que compras. Las cargas guardan el punto del token. La duplicidad sigue siendo UNIQUE `(empresa_id, numero_autorizacion)`. Un solo job activo por empresa, también en base de datos (índice único parcial).

**Decisiones técnicas heredadas de disar (adoptadas):**
- Lotes (registro de proveedores y envío): procesamiento parcial por fila con resultado por fila. Homologación masiva: todo o nada.
- Estado derivado: 0 homologados → PENDIENTE; algunos → PROCESADO; todos → HOMOLOGADO. REGISTRADO solo al enviar y es final.
- Job: estados PENDIENTE / EN_CURSO / COMPLETADO; líneas PENDIENTE / CREADO / OMITIDO / ERROR. Un job activo por empresa.
- Textos: mayúscula inicial en sistema; datos del usuario en MAYÚSCULAS (AGENTS.md prevalece sobre la memoria de disar, que pedía formato oración en textos de sistema; aquí se usa formato oración para sistema, como AGENTS.md).
- Errores en XML y clave inválidos: ERROR en línea dentro de 201 (así está en el código de disar; el texto de disar decía 422).
