/* Tipos de dominio de pagos a proveedores. Camel case; los DTO snake_case viven en infrastructure. */

/** Estado del pago. Sin borrador: nace PROCESADO y solo puede pasar a ANULADO. */
export type EstadoPago = "PROCESADO" | "ANULADO";

/** Tipo de documento de la cuota: COM (compra) o NVC (nota de venta de compra). */
export type TipoDocumentoPago = "COM" | "NVC";

/** Proveedor de una fila del listado. */
export interface ProveedorPago {
  id: number;
  nombre: string;
  identificacion: string;
  correo: string | null;
}

/** Proveedor para selectores (modal y filtros). */
export interface ProveedorOpcionPago {
  id: number;
  nombre: string;
  identificacion: string;
}

/** Fila del listado de pagos. */
export interface FilaPago {
  id: number;
  numero: number;
  proveedor: ProveedorPago;
  fecha: string;
  estado: EstadoPago;
  descripcion: string | null;
  documentos: string;
  formas: string;
  total: number;
  pagado: number;
  retencion: number;
  creadoPor: string | null;
  procesadoPor: string | null;
  creadoEn: string | null;
  procesadoEn: string | null;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesPagos {
  total: number;
  pagado: number;
  retencion: number;
}

/** Consulta del listado tal como la envía la tabla (nombres del backend ya traducidos). */
export interface ConsultaPagos {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  estado?: EstadoPago;
  proveedorId?: number;
  formaPagoId?: number;
  cuentaBancariaId?: number;
  fechaDesde?: string;
  fechaHasta?: string;
}

export interface ListadoPagos {
  items: FilaPago[];
  total: number;
  page: number;
  size: number;
  totales: TotalesPagos;
}

/** Fila de la pestaña AUDITORÍA (incluye eliminados). */
export interface FilaAuditoriaPago {
  pagoId: number;
  numero: number;
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface ListadoAuditoriaPagos {
  items: FilaAuditoriaPago[];
  total: number;
  page: number;
  size: number;
}

/** Forma de pago usada en un pago (ya guardada). */
export interface FormaPagada {
  id: number;
  formaPago: { id: number; codigo: string; nombre: string };
  cuentaBancaria: { id: number; banco: string | null; numero: string | null } | null;
  numeroDocumento: string;
  monto: number;
  vigente: boolean;
}

/** Cuota de CxP afectada por el pago. */
export interface CuotaAfectadaPago {
  cuotaId: number;
  tipoDocumento: TipoDocumentoPago;
  documentoId: number;
  numeroDocumento: string | null;
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
}

export interface AnulacionPago {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

export interface AuditoriaPago {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface BanderasPago {
  puedeAnular: boolean;
}

/** Detalle del pago (drawer). */
export interface DetallePago {
  id: number;
  numero: number;
  proveedor: ProveedorOpcionPago;
  fecha: string;
  descripcion: string | null;
  estado: EstadoPago;
  total: number;
  procesadoEn: string | null;
  procesadoPor: string | null;
  formas: FormaPagada[];
  cuotas: CuotaAfectadaPago[];
  trazabilidad: string[];
  anulacion: AnulacionPago | null;
  auditoria: AuditoriaPago;
  banderas: BanderasPago;
}

/** Cuota pendiente de un proveedor (selección del modal NUEVO PAGO). */
export interface CuotaPendientePago {
  id: number;
  proveedorId: number;
  tipoDocumento: TipoDocumentoPago;
  documentoId: number;
  numeroDocumento: string | null;
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
  retencion: number;
  pagado: number;
  saldo: number;
  estado: string;
}

/** Forma de pago para selectores (solo las que aplican a compra). */
export interface FormaPagoOpcion {
  id: number;
  codigo: string;
  nombre: string;
}

/** Cuenta bancaria para selectores. */
export interface CuentaBancariaOpcion {
  id: number;
  banco: string | null;
  numero: string;
  tipo: string;
}

/** Forma de pago del formulario: monto como texto canónico (punto decimal, 2 decimales). */
export interface FormaPagoInput {
  formaPagoId: number;
  monto: string;
  cuentaBancariaId: number | null;
  numeroDocumento: string | null;
}

/** Cuerpo de alta de pago. Las cuotas y la fecha las valida el backend. */
export interface PagoInput {
  proveedorId: number;
  fecha: string;
  descripcion: string | null;
  cuotasIds: number[];
  total: string;
  formas: FormaPagoInput[];
}

/** Resultado mínimo del alta (el detalle se vuelve a leer). */
export interface PagoCreado {
  id: number;
  numero: number;
  total: number;
  estado: EstadoPago;
}
