/* Tipos de dominio de cuentas por cobrar (cuotas de facturas de venta). Camel case; los DTO snake_case viven en infrastructure. */

/** Tipo de documento: solo FAC (factura). */
export type TipoDocumentoCxc = "FAC";

/** Estado visible de la cuota o del documento (VENCIDA se calcula en backend). */
export type EstadoCxc = "PENDIENTE" | "PARCIAL" | "VENCIDA" | "PAGADA" | "ANULADA";

/** Tramo de cartera de una cuota. */
export type CarteraCxc = "POR_VENCER" | "1_30" | "31_60" | "61_90" | "MAS_90";

/** Documento abierto en el drawer (viaja en la URL como ?doc=FAC-12). */
export interface DocumentoRefCxc {
  tipo: TipoDocumentoCxc;
  id: number;
}

/** Fila del listado de cartera: una por cuota. Fechas "YYYY-MM-DD"; montos en número. */
export interface CuotaCxc {
  id: number;
  clienteId: number;
  nombre: string;
  identificacion: string;
  tipoIdentificacion: string;
  telefono: string | null;
  correo: string | null;
  tipoDocumento: TipoDocumentoCxc;
  documentoId: number;
  numeroDocumento: string | null;
  numeroRecibo: string | null;
  totalDocumento: number | null;
  numeroCuota: number;
  fechaEmision: string;
  fechaVencimiento: string;
  dias: number | null;
  cartera: CarteraCxc;
  monto: number;
  pagado: number;
  retencion: number;
  saldo: number;
  pendiente: number;
  estado: EstadoCxc;
  /** Estado guardado de la cuota (PENDIENTE, PARCIAL, PAGADA, ANULADA). PAGADA bloquea la edición. */
  estadoCuota: string;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesCxc {
  cuota: number;
  pagado: number;
  retencion: number;
  saldo: number;
  pendiente: number;
}

/** Filtros de la cartera tal como viajan en la URL de la tabla (nombres del backend). */
export interface ConsultaCarteraCxc {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  clienteId?: number;
  cartera?: CarteraCxc;
  estado?: EstadoCxc;
  emisionDesde?: string;
  emisionHasta?: string;
  venceDesde?: string;
  venceHasta?: string;
  soloVencidas?: boolean;
}

export interface ListadoCarteraCxc {
  items: CuotaCxc[];
  total: number;
  page: number;
  size: number;
  totales: TotalesCxc;
}

/** Cliente para el buscador de filtros (solo lo necesario). */
export interface ClienteCxc {
  id: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
}

export interface CabeceraCxc {
  tipoDocumento: TipoDocumentoCxc;
  documentoId: number;
  numeroDocumento: string;
  fechaEmision: string;
  fechaVencimiento: string | null;
  total: number;
  estado: string;
  tipoCredito: string | null;
  periodicidad: string | null;
  cliente: ClienteCxc;
}

export interface KpisCxc {
  total: number;
  pagado: number;
  retencion: number;
  saldo: number;
  /** Saldo de las cuotas vencidas (VENCIDO). */
  pendiente: number;
  cuotas: number;
  cuotasVencidas: number;
  cuotasPagadas: number;
  estadoCartera: EstadoCxc;
}

/** Cobro que afecta una cuota. Fase 6: hoy el backend devuelve lista vacía. */
export interface CobroAplicadoCxc {
  cuotaId: number;
  referencia: string;
  fecha: string;
  monto: number;
  estado: string;
  cobroId: number;
  numero: number;
  numeroCuota: number;
}

/** Cambio de monto o fecha de una cuota (historial del cronograma). */
export interface CambioCxc {
  id: number;
  numeroCuota: number;
  /** "monto" o "fecha_vencimiento". */
  campo: string;
  valorAnterior: string | null;
  valorNuevo: string | null;
  cambiadoPor: string | null;
  cambiadoEn: string;
}

/** Fila de auditoría de una cuota (vigente o eliminada). */
export interface FilaAuditoriaCxc {
  cuotaId: number;
  tipoDocumento: TipoDocumentoCxc;
  numeroDocumento: string | null;
  numeroCuota: number;
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface ListadoAuditoriaCxc {
  items: FilaAuditoriaCxc[];
  total: number;
  page: number;
  size: number;
}

export interface DocumentoCxc {
  cabecera: CabeceraCxc;
  kpis: KpisCxc;
  /** False si el documento está anulado o no tiene cuotas editables. */
  editable: boolean;
  cuotas: CuotaCxc[];
  cobrosAplicados: CobroAplicadoCxc[];
  cambios: CambioCxc[];
  auditoria: FilaAuditoriaCxc[];
}

/** Edición de una cuota. Monto y fecha van null si no cambian (el backend exige al menos uno). */
export interface CambioCronogramaCxc {
  cuotaId: number;
  monto: string | null;
  fechaVencimiento: string | null;
}

/** Vista previa de GENERAR CUENTAS ANTERIORES. */
export interface VistaPreviaAnterioresCxc {
  cantidad: number;
  total: number;
}

/** Resultado de GENERAR CUENTAS ANTERIORES. */
export interface ResultadoAnterioresCxc {
  creadas: number;
  total: number;
}
