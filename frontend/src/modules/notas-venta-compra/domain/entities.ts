/* Tipos de dominio de notas de venta en compras. Camel case; los DTO snake_case viven en infrastructure. Montos en número. */

/** Estado de la nota de venta en compras. */
export type EstadoNota = "BORRADOR" | "PROCESADA" | "ANULADA";

/** Tipo de impuesto de una línea (valores que acepta el backend). */
export type TipoImpuesto = "0" | "5" | "15" | "no_objeto" | "exento_iva";

/** Referencia con id y nombre (crédito, bodega, forma de pago, proveedor). */
export interface ReferenciaNota {
  id: number;
  nombre: string;
}

/** Fila del listado: una por nota. */
export interface FilaNota {
  id: number;
  numeroNota: string;
  proveedorId: number;
  proveedorNombre: string;
  proveedorIdentificacion: string;
  fechaEmision: string;
  fechaVencimiento: string | null;
  numeroAutorizacion: string | null;
  subtotal: number;
  descuento: number;
  total: number;
  pagado: number;
  saldo: number;
  estado: EstadoNota;
  /** PENDIENTE (quedan productos por ingresar), INGRESADO o vacío si no aplica. */
  stock: string;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesNotas {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
  pagado: number;
  saldo: number;
  /** Opcional: solo viene si el backend lo informa en el listado. */
  descuento?: number;
}

/** Consulta del listado tal como viaja en la URL de la tabla. */
export interface ConsultaNotas {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  estado?: EstadoNota;
  proveedorId?: number;
  emisionDesde?: string;
  emisionHasta?: string;
}

export interface ListadoNotas {
  items: FilaNota[];
  total: number;
  page: number;
  size: number;
  totales: TotalesNotas;
}

/** Campos de creación, actualización y eliminación (nombres de usuario ya resueltos). */
export interface AuditoriaNota {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface FilaAuditoriaNota extends AuditoriaNota {
  id: number;
  numeroNota: string;
  estado: EstadoNota;
}

export interface ListadoAuditoriaNotas {
  items: FilaAuditoriaNota[];
  total: number;
  page: number;
  size: number;
}

/** Línea de la nota. Producto o servicio viene del catálogo de ítems. */
export interface ItemNota {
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
}

/** Cuota de la nota (CxP). */
export interface CuotaNota {
  id: number;
  numeroCuota: number;
  fechaEmision: string;
  fechaVencimiento: string;
  monto: number;
  pagado: number;
  saldo: number;
  estado: string;
}

/** Movimiento de inventario ligado a la nota (ingreso o reverso). */
export interface MovimientoNota {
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

export interface AnulacionNota {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

/** Acciones permitidas según el estado y la trazabilidad (las decide el backend). */
export interface BanderasNota {
  puedeEditar: boolean;
  puedeProcesar: boolean;
  puedeIngresarStock: boolean;
  puedeAnular: boolean;
  puedeEliminar: boolean;
}

export interface TotalesDetalleNota {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
}

export interface ProveedorNota {
  id: number;
  nombre: string;
  identificacion: string;
}

/** Detalle completo de la nota (drawer y edición). */
export interface DetalleNota {
  id: number;
  numeroNota: string;
  estado: EstadoNota;
  proveedor: ProveedorNota;
  fechaEmision: string;
  fechaVencimiento: string | null;
  fechaPago: string | null;
  fechaAutorizacionSri: string | null;
  numeroAutorizacion: string | null;
  tipoCredito: ReferenciaNota | null;
  bodega: ReferenciaNota | null;
  formaPago: ReferenciaNota | null;
  notas: string | null;
  porcentaje: number;
  totales: TotalesDetalleNota;
  descuento: number;
  items: ItemNota[];
  cuotas: CuotaNota[];
  movimientos: MovimientoNota[];
  /** Pagos aplicados a las cuotas (snake_case del backend, tal como lo entrega el listado de pagos). */
  pagosAplicados: Record<string, unknown>[];
  anulacion: AnulacionNota | null;
  auditoria: AuditoriaNota;
  procesado: { en: string | null; por: string | null };
  inventarioIngresadoEn: string | null;
  banderas: BanderasNota;
}

/** Fila de cronograma calculada por la vista previa (no persistida). */
export interface CuotaPrevistaNota {
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
  saldo: number;
}

export interface VistaPreviaNota {
  totales: TotalesDetalleNota;
  lineas: ItemNota[];
  cronograma: CuotaPrevistaNota[];
}

/** Línea del formulario de borrador (texto, como lo escribe el usuario). */
export interface ItemNotaInput {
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

/** Cuerpo del formulario de borrador (camel case). La infraestructura lo convierte a snake_case. */
export interface NotaInput {
  numeroNota: string;
  proveedorId: number;
  fechaEmision: string;
  fechaVencimiento: string | null;
  fechaPago: string | null;
  tipoCreditoId: number | null;
  bodegaId: number | null;
  formaPagoId: number | null;
  numeroAutorizacion: string | null;
  notas: string | null;
  items: ItemNotaInput[];
}

/** Datos de PROCESAR: autorización del SRI, su fecha y fechas opcionales de vencimiento y pago. */
export interface ProcesarNotaInput {
  numeroAutorizacion: string;
  /** "YYYY-MM-DD"; la infraestructura la envía como fecha y hora. */
  fechaAutorizacionSri: string;
  /** "YYYY-MM-DD" o null. */
  fechaVencimiento: string | null;
  /** "YYYY-MM-DD" o null. */
  fechaPago: string | null;
}

/** Edición de detalles de nota procesada (PATCH /detalles). Nulos no cambian. */
export interface DetallesNotaInput {
  notas: string | null;
  numeroAutorizacion: string | null;
  /** "YYYY-MM-DD" o null. */
  fechaAutorizacionSri: string | null;
}

/** Línea para ingresar stock: ítem de la nota y bodega destino. */
export interface LineaIngresoNota {
  itemId: number;
  bodegaId: number;
}

/** Opciones de catálogo para los selectores del formulario. */
export interface OpcionCatalogoNota {
  id: number;
  nombre: string;
}

export interface ItemCatalogoNota {
  tipo: "PRODUCTO" | "SERVICIO";
  id: number;
  codigo: string | null;
  nombre: string;
  tipoImpuesto: string;
  aplicaInventario: boolean;
  precioCompra: number | null;
}

export interface ProveedorOpcionNota {
  id: number;
  nombre: string;
  identificacion: string;
}
