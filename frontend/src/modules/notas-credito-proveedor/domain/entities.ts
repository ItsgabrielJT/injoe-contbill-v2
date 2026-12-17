/* Tipos de dominio de notas de crédito de proveedor. Camel case; los DTO snake_case viven en infrastructure. Montos en número. */

/** Estado de la nota de crédito. */
export type EstadoNc = "BORRADOR" | "PROCESADA" | "ANULADA";

/** VALORADA: solo rebaja el valor; DEVOLUCIÓN: además devuelve la mercadería a bodega. */
export type TipoNc = "VALORADA" | "DEVOLUCION";

/** Fila del listado: una por nota de crédito. */
export interface FilaNc {
  id: number;
  numero: string;
  compraId: number;
  compraNumero: string | null;
  proveedorId: number;
  proveedorNombre: string;
  proveedorIdentificacion: string;
  fechaEmision: string;
  numeroAutorizacion: string | null;
  tipo: TipoNc;
  motivo: string | null;
  subtotal: number;
  iva: number;
  total: number;
  aplicado: number;
  porAplicar: number;
  estado: EstadoNc;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesNc {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
  aplicado: number;
  porAplicar: number;
}

/** Consulta del listado tal como viaja en la URL de la tabla. */
export interface ConsultaNc {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  estado?: EstadoNc;
  tipo?: TipoNc;
  proveedorId?: number;
  emisionDesde?: string;
  emisionHasta?: string;
}

export interface ListadoNc {
  items: FilaNc[];
  total: number;
  page: number;
  size: number;
  totales: TotalesNc;
}

/** Campos de creación, actualización y eliminación (nombres de usuario ya resueltos). */
export interface AuditoriaNc {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface FilaAuditoriaNc extends AuditoriaNc {
  id: number;
  numero: string;
  estado: EstadoNc;
}

export interface ListadoAuditoriaNc {
  items: FilaAuditoriaNc[];
  total: number;
  page: number;
  size: number;
}

/** Línea de la nota: ítem de la compra acreditado. */
export interface ItemNc {
  id: number | null;
  compraItemId: number;
  productoId: number | null;
  servicioId: number | null;
  bodegaId: number | null;
  bodegaNombre: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  descuentoPorcentaje: number;
  tipoImpuesto: string;
  subtotal: number;
  ivaAmount: number;
  total: number;
  movimientoInventarioId: number | null;
  inventarioEgresadoEn: string | null;
}

/** Cuota de la compra que la nota descontó (CxP). */
export interface CuotaDescontadaNc {
  cuotaId: number;
  numeroCuota: number;
  fechaVencimiento: string | null;
  monto: number;
}

/** Movimiento de inventario ligado a la nota (salida o reverso). */
export interface MovimientoNc {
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

/** Cambio de cuotas de la nota (historial). `antes` y `despues` son las asignaciones tal como las guardó el backend. */
export interface ReasignacionNc {
  antes: Record<string, unknown>[];
  despues: Record<string, unknown>[];
  totalAntes: number;
  totalDespues: number;
  cambiadoPor: string | null;
  cambiadoEn: string;
}

export interface AnulacionNc {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

/** Acciones permitidas según el estado y la trazabilidad (las decide el backend). */
export interface BanderasNc {
  puedeEditar: boolean;
  puedeProcesar: boolean;
  puedeAnular: boolean;
  puedeReasignar: boolean;
  puedeEliminar: boolean;
}

export interface TotalesDetalleNc {
  subtotal: number;
  imponible: number;
  imponible0: number;
  iva: number;
  total: number;
}

/** Detalle completo de la nota de crédito (drawer y edición). */
export interface DetalleNc {
  id: number;
  numero: string;
  tipo: TipoNc;
  estado: EstadoNc;
  compra: { id: number; numero: string | null; fecha: string | null };
  proveedor: { id: number; nombre: string; identificacion: string };
  fechaEmision: string;
  numeroAutorizacion: string | null;
  claveAcceso: string | null;
  motivoCodigo: string | null;
  motivo: string | null;
  observacion: string | null;
  totales: TotalesDetalleNc;
  descuento: number;
  items: ItemNc[];
  cuotas: CuotaDescontadaNc[];
  movimientos: MovimientoNc[];
  reasignaciones: ReasignacionNc[];
  anulacion: AnulacionNc | null;
  auditoria: AuditoriaNc;
  procesado: { en: string | null; por: string | null };
  aplicadoEn: string | null;
  inventarioEgresadoEn: string | null;
  banderas: BanderasNc;
}

/** Proveedor para los selectores (búsqueda remota). */
export interface ProveedorOpcionNc {
  id: number;
  nombre: string;
  identificacion: string;
}

/** Compra procesada para el selector del formulario (datos mínimos). */
export interface CompraOpcionNc {
  id: number;
  numero: string;
  fecha: string;
  proveedorId: number;
  proveedorNombre: string;
  proveedorIdentificacion: string;
  total: number;
}

/** Línea de la compra con lo necesario para acreditarla. */
export interface ItemCompraNc {
  id: number;
  codigo: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  productoId: number | null;
  servicioId: number | null;
  bodegaId: number | null;
  bodegaNombre: string | null;
  /** Opcional: cantidad ya devuelta en otras notas de crédito. Si no llega, el tope es la cantidad comprada. */
  cantidadDevuelta?: number | null;
}

/** Cuota de la compra, para reasignar la nota. */
export interface CuotaCompraNc {
  id: number;
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
  saldo: number;
  estado: string;
}

/** Compra completa (solo lo que usa la nota de crédito). */
export interface CompraDetalleNc {
  id: number;
  numero: string;
  estado: string;
  proveedorId: number;
  proveedorNombre: string;
  proveedorIdentificacion: string;
  items: ItemCompraNc[];
  cuotas: CuotaCompraNc[];
}

/** Línea del formulario: cantidad a acreditar (texto; vacío = no se acredita) y bodega. */
export interface LineaNcInput {
  compraItemId: number;
  cantidad: string;
  bodegaId: number | null;
}

/** Cuerpo del formulario de borrador (camel case). La infraestructura lo convierte a snake_case. */
export interface NotaCreditoInput {
  numero: string;
  compraId: number;
  fechaEmision: string;
  tipo: TipoNc;
  motivoCodigo: string | null;
  motivo: string | null;
  observacion: string | null;
  numeroAutorizacion: string | null;
  claveAcceso: string | null;
  lineas: LineaNcInput[];
}

/** Asignación de la reasignación: cuota de la compra y monto. */
export interface AsignacionNc {
  cuotaId: number;
  monto: string;
}
