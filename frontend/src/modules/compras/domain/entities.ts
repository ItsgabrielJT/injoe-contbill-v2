/* Tipos de dominio de compras. Camel case; los DTO snake_case viven en infrastructure. Montos en número. */

/** Estado de la compra. */
export type EstadoCompra = "BORRADOR" | "PROCESADA" | "ANULADA";

/** Tipo de impuesto de una línea (valores que acepta el backend). */
export type TipoImpuesto = "0" | "5" | "15" | "no_objeto" | "exento_iva";

/** Referencia con id y nombre (crédito, bodega, forma de pago, proveedor). */
export interface ReferenciaCompra {
  id: number;
  nombre: string;
}

/** Fila del listado: una por compra. */
export interface FilaCompra {
  id: number;
  numeroDocumento: string;
  proveedorId: number;
  proveedorNombre: string;
  proveedorIdentificacion: string;
  fechaEmision: string;
  fechaAutorizacionSri: string | null;
  tipoCompraCodigo: string | null;
  tipoCompraDescripcion: string | null;
  tipoCreditoNombre: string | null;
  subtotal: number;
  imponible: number;
  imponible0: number;
  porcentaje: number;
  iva: number;
  total: number;
  pagado: number;
  retencion: number;
  saldo: number;
  estado: EstadoCompra;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesCompras {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
  pagado: number;
  retencion: number;
  saldo: number;
}

/** Consulta del listado tal como viaja en la URL de la tabla. */
export interface ConsultaCompras {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  estado?: EstadoCompra;
  proveedorId?: number;
  tipoCreditoId?: number;
  emisionDesde?: string;
  emisionHasta?: string;
}

export interface ListadoCompras {
  items: FilaCompra[];
  total: number;
  page: number;
  size: number;
  totales: TotalesCompras;
}

/** Campos de creación, actualización y eliminación (nombres de usuario ya resueltos). */
export interface AuditoriaCompra {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface FilaAuditoriaCompra extends AuditoriaCompra {
  id: number;
  numeroDocumento: string;
  estado: EstadoCompra;
}

export interface ListadoAuditoriaCompras {
  items: FilaAuditoriaCompra[];
  total: number;
  page: number;
  size: number;
}

/** Línea de compra. Producto o servicio viene del catálogo de ítems. */
export interface ItemCompra {
  id: number | null;
  productoId: number | null;
  servicioId: number | null;
  bodegaId: number | null;
  bodegaNombre: string | null;
  codigo: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  descuentoPorcentaje: number;
  tipoImpuesto: TipoImpuesto;
  subtotal: number;
  ivaAmount: number;
  total: number;
  movimientoInventarioId: number | null;
  inventarioIngresadoEn: string | null;
  /** Cantidad devuelta por nota de crédito; solo llega en el detalle de la compra. */
  cantidadDevuelta?: number | null;
}

/** Retención calculada o guardada en la compra. */
export interface RetencionCompra {
  id: number | null;
  tipoRetencionId: number;
  tipo: string | null;
  codigoSri: string | null;
  nombre: string | null;
  baseImponible: number;
  porcentaje: number;
  valorRetenido: number;
}

/** Cuota de la compra (CxP). La retención se resta del saldo. */
export interface CuotaCompra {
  id: number;
  numeroCuota: number;
  fechaEmision: string;
  fechaVencimiento: string;
  monto: number;
  pagado: number;
  retencion: number;
  saldo: number;
  estado: string;
}

/** Movimiento de inventario ligado a la compra (ingreso o reverso). */
export interface MovimientoCompra {
  id: number;
  codigo: string;
  tipo: string;
  bodegaId: number;
  bodegaNombre: string | null;
  descripcion: string;
  esReverso: boolean;
  motivo: string | null;
  lineas: { producto: string; cantidad: number }[];
}

export interface AnulacionCompra {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

/** Acciones permitidas según el estado y la trazabilidad (las decide el backend). */
export interface BanderasCompra {
  puedeEditar: boolean;
  puedeProcesar: boolean;
  puedeIngresarStock: boolean;
  puedeAnular: boolean;
  puedeEliminar: boolean;
}

export interface TotalesDetalleCompra {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
}

export interface ProveedorCompra {
  id: number;
  nombre: string;
  identificacion: string;
}

export interface SustentoCompra {
  id: number;
  codigo: string;
  descripcion: string;
}

/** Detalle completo de la compra (drawer y edición). */
export interface DetalleCompra {
  id: number;
  numeroDocumento: string;
  estado: EstadoCompra;
  proveedor: ProveedorCompra;
  fechaEmision: string;
  fechaVencimiento: string | null;
  fechaPago: string | null;
  fechaAutorizacionSri: string | null;
  numeroAutorizacion: string | null;
  tipoCredito: ReferenciaCompra | null;
  sustento: SustentoCompra | null;
  bodega: ReferenciaCompra | null;
  formaPago: ReferenciaCompra | null;
  notas: string | null;
  terminos: string | null;
  porcentaje: number;
  /** Etiqueta de tarifa del backend: "15%", "5%", "0%", "MIXTO"… o vacía. */
  porcentajeEtiqueta: string;
  totales: TotalesDetalleCompra;
  descuento: number;
  items: ItemCompra[];
  retenciones: RetencionCompra[];
  cuotas: CuotaCompra[];
  movimientos: MovimientoCompra[];
  /** Lo llena la fase de pagos a proveedores; hoy llega vacío. */
  pagosAplicados: Record<string, unknown>[];
  anulacion: AnulacionCompra | null;
  auditoria: AuditoriaCompra;
  procesado: { en: string | null; por: string | null };
  inventarioIngresadoEn: string | null;
  banderas: BanderasCompra;
}

/** Fila de cronograma calculada por la vista previa (no persistida). */
export interface CuotaPrevista {
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
  retencion: number;
  saldo: number;
}

export interface VistaPreviaCompra {
  totales: TotalesDetalleCompra;
  lineas: ItemCompra[];
  retenciones: RetencionCompra[];
  cronograma: CuotaPrevista[];
}

/** Cuerpo del formulario de borrador (camel case). La infraestructura lo convierte a snake_case. */
export interface ItemCompraInput {
  productoId: number | null;
  servicioId: number | null;
  bodegaId: number | null;
  codigo: string | null;
  descripcion: string | null;
  cantidad: string;
  precioUnitario: string;
  descuentoPorcentaje: string;
  tipoImpuesto: TipoImpuesto;
}

export interface CompraInput {
  numeroDocumento: string;
  proveedorId: number;
  fechaEmision: string;
  fechaVencimiento: string | null;
  fechaPago: string | null;
  tipoCreditoId: number | null;
  sustentoTributarioId: number | null;
  bodegaId: number | null;
  formaPagoId: number | null;
  numeroAutorizacion: string | null;
  notas: string | null;
  terminos: string | null;
  retencionesIds: number[];
  items: ItemCompraInput[];
}

/** Edición de detalles de compra procesada (PATCH /detalles). Nulos o undefined no cambian. */
export interface DetallesCompraInput {
  notas: string | null;
  numeroAutorizacion: string | null;
  /** "YYYY-MM-DD" o null. */
  fechaAutorizacionSri: string | null;
  sustentoTributarioId: number | null;
  retencionesIds: number[];
}

/** Datos de PROCESAR: autorización del SRI y su fecha. */
export interface ProcesarCompraInput {
  numeroAutorizacion: string;
  /** "YYYY-MM-DD"; la infraestructura la envía como fecha y hora. */
  fechaAutorizacionSri: string;
}

/** Línea para ingresar stock: ítem de la compra y bodega destino. */
export interface LineaIngresoCompra {
  itemId: number;
  bodegaId: number;
}

/** Opciones de catálogo para los selectores del formulario. */
export interface OpcionCatalogo {
  id: number;
  nombre: string;
}

export interface ItemCatalogoCompra {
  tipo: "PRODUCTO" | "SERVICIO";
  id: number;
  codigo: string | null;
  nombre: string;
  tipoImpuesto: string;
  aplicaInventario: boolean;
  precioCompra: number | null;
}

export interface TipoRetencionCompra {
  id: number;
  tipo: string;
  codigoSri: string;
  porcentaje: number;
  nombre: string;
}

export interface ProveedorOpcion {
  id: number;
  nombre: string;
  identificacion: string;
}

/** Valores por defecto al elegir proveedor en compras: dirección y retenciones (solo si la empresa es agente). */
export interface DefaultsProveedorCompra {
  esAgenteRetencion: boolean;
  direccion: string | null;
  tiposRetencion: TipoRetencionCompra[];
}

/* Importación de XML / RIDE del SRI. */

export type FormatoImportacion = "XML" | "RIDE";

export type OrigenSugerencia = "TABLA" | "CODIGO";

export interface SugerenciaImportacion {
  origen: OrigenSugerencia | null;
  homologacionId: number | null;
  productoId: number | null;
  servicioId: number | null;
  nombre: string | null;
}

export interface LineaImportada {
  indice: number;
  codigoPrincipal: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  descuento: number;
  descuentoPorcentaje: number;
  subtotal: number;
  codigoTarifa: string | null;
  tipoImpuesto: TipoImpuesto | null;
  sugerencia: SugerenciaImportacion;
}

export interface TotalesImportados {
  subtotal15: number;
  iva15: number;
  subtotal5: number;
  iva5: number;
  subtotal0: number;
  subtotalObjeto: number;
  subtotalExento: number;
  descuento: number;
  total: number;
}

export interface ProveedorImportado {
  id: number;
  identificacion: string;
  nombres: string;
  activo: boolean;
}

export interface ProveedorNuevoImportado {
  identificacion: string;
  nombres: string;
  razonSocial: string | null;
  tipoPersona: string | null;
}

export interface VistaPreviaImportacion {
  formato: FormatoImportacion;
  xmlContent: string | null;
  claveAcceso: string | null;
  numeroAutorizacion: string | null;
  fechaAutorizacionSri: string | null;
  numeroDocumento: string;
  fechaEmision: string;
  emisor: { ruc: string; razonSocial: string };
  compradorIdentificacion: string | null;
  proveedor: ProveedorImportado | null;
  proveedorNuevo: ProveedorNuevoImportado | null;
  totales: TotalesImportados;
  lineas: LineaImportada[];
  advertencias: string[];
}

/** Datos editables del proveedor que se crea al confirmar. */
export interface ProveedorNuevoConfirmarInput {
  identificacion: string;
  nombres: string;
  razonSocial: string | null;
  tipoPersona: string | null;
  direccion: string | null;
  telefono: string | null;
  correo: string | null;
}

export interface LineaConfirmarInput {
  codigoPrincipal: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  descuentoPorcentaje: number;
  tipoImpuesto: TipoImpuesto;
  productoId: number | null;
  servicioId: number | null;
  bodegaId: number | null;
  recordarHomologacion: boolean;
}

export interface ConfirmarImportacionInput {
  xmlContent: string | null;
  claveAcceso: string | null;
  numeroAutorizacion: string | null;
  fechaAutorizacionSri: string | null;
  numeroDocumento: string;
  fechaEmision: string;
  proveedorId: number | null;
  proveedorNuevo: ProveedorNuevoConfirmarInput | null;
  bodegaId: number | null;
  tipoCreditoId: number | null;
  sustentoTributarioId: number | null;
  notas: string | null;
  lineas: LineaConfirmarInput[];
}

/** Homologación código de proveedor → producto/servicio. */
export interface HomologacionProveedor {
  id: number;
  proveedorId: number;
  codigoProveedor: string;
  productoId: number | null;
  servicioId: number | null;
  nombre: string;
  origen: string | null;
}
