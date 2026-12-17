/* Tipos de dominio de cobros a clientes. Camel case; los DTO snake_case viven en infrastructure. */

/** Estado del cobro. Sin borrador: nace PROCESADO y solo puede pasar a ANULADO. */
export type EstadoCobro = "PROCESADO" | "ANULADO";

/** Tipo de documento de la cuota: solo FAC (factura). */
export type TipoDocumentoCobro = "FAC";

/** Cliente de una fila del listado. */
export interface ClienteCobro {
  id: number;
  nombre: string;
  identificacion: string;
  correo: string | null;
}

/** Cliente para selectores (modal y filtros). */
export interface ClienteOpcionCobro {
  id: number;
  nombre: string;
  identificacion: string;
}

/** Fila del listado de cobros. */
export interface FilaCobro {
  id: number;
  numero: number;
  cliente: ClienteCobro;
  fecha: string;
  estado: EstadoCobro;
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
export interface TotalesCobros {
  total: number;
  pagado: number;
  retencion: number;
}

/** Consulta del listado tal como la envía la tabla (nombres del backend ya traducidos). */
export interface ConsultaCobros {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  estado?: EstadoCobro;
  clienteId?: number;
  formaPagoId?: number;
  cuentaBancariaId?: number;
  fechaDesde?: string;
  fechaHasta?: string;
}

export interface ListadoCobros {
  items: FilaCobro[];
  total: number;
  page: number;
  size: number;
  totales: TotalesCobros;
}

/** Fila de la pestaña AUDITORÍA (incluye eliminados). */
export interface FilaAuditoriaCobro {
  cobroId: number;
  numero: number;
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface ListadoAuditoriaCobros {
  items: FilaAuditoriaCobro[];
  total: number;
  page: number;
  size: number;
}

/** Forma de cobro usada en un cobro (ya guardada). */
export interface FormaCobrada {
  id: number;
  formaPago: { id: number; codigo: string; nombre: string };
  cuentaBancaria: { id: number; banco: string | null; numero: string | null } | null;
  numeroDocumento: string;
  monto: number;
  vigente: boolean;
}

/** Cuota de CxC afectada por el cobro. */
export interface CuotaAfectadaCobro {
  cuotaId: number;
  tipoDocumento: TipoDocumentoCobro;
  documentoId: number;
  numeroDocumento: string | null;
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
}

export interface AnulacionCobro {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

export interface AuditoriaCobro {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface BanderasCobro {
  puedeAnular: boolean;
}

/** Detalle del cobro (drawer). */
export interface DetalleCobro {
  id: number;
  numero: number;
  cliente: ClienteOpcionCobro;
  fecha: string;
  descripcion: string | null;
  estado: EstadoCobro;
  total: number;
  procesadoEn: string | null;
  procesadoPor: string | null;
  formas: FormaCobrada[];
  cuotas: CuotaAfectadaCobro[];
  trazabilidad: string[];
  anulacion: AnulacionCobro | null;
  auditoria: AuditoriaCobro;
  banderas: BanderasCobro;
}

/** Cuota pendiente de un cliente (selección del modal NUEVO COBRO). */
export interface CuotaPendienteCobro {
  id: number;
  clienteId: number;
  tipoDocumento: TipoDocumentoCobro;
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

/** Forma de cobro para selectores (solo las que aplican a venta). */
export interface FormaCobroOpcion {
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

/** Forma de cobro del formulario: monto como texto canónico (punto decimal, 2 decimales). */
export interface FormaCobroInput {
  formaPagoId: number;
  monto: string;
  cuentaBancariaId: number | null;
  numeroDocumento: string | null;
}

/** Cuerpo de alta de cobro. Las cuotas y la fecha las valida el backend. */
export interface CobroInput {
  clienteId: number;
  fecha: string;
  descripcion: string | null;
  cuotasIds: number[];
  total: string;
  formas: FormaCobroInput[];
}

/** Resultado mínimo del alta (el detalle se vuelve a leer). */
export interface CobroCreado {
  id: number;
  numero: number;
  total: number;
  estado: EstadoCobro;
}
