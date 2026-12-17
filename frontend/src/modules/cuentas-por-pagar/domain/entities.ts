/* Tipos de dominio de cuentas por pagar (cuotas de compras y notas de venta de compra). Camel case; los DTO snake_case viven en infrastructure. */

/** Tipo de documento: COM (compra) o NVC (nota de venta de compra). */
export type TipoDocumentoCxp = "COM" | "NVC";

/** Estado visible de la cuota o del documento (VENCIDA se calcula en backend). */
export type EstadoCxp = "PENDIENTE" | "PARCIAL" | "VENCIDA" | "PAGADA" | "ANULADA";

/** Tramo de cartera de una cuota. */
export type CarteraCxp = "POR_VENCER" | "1_30" | "31_60" | "61_90" | "MAS_90";

/** Documento abierto en el drawer (viaja en la URL como ?doc=COM-12). */
export interface DocumentoRefCxp {
  tipo: TipoDocumentoCxp;
  id: number;
}

/** Fila del listado de cartera: una por cuota. Fechas "YYYY-MM-DD"; montos en número. */
export interface CuotaCxp {
  id: number;
  proveedorId: number;
  nombre: string;
  identificacion: string;
  tipoIdentificacion: string;
  telefono: string | null;
  correo: string | null;
  tipoDocumento: TipoDocumentoCxp;
  documentoId: number;
  numeroDocumento: string | null;
  totalDocumento: number | null;
  numeroCuota: number;
  fechaEmision: string;
  fechaVencimiento: string;
  dias: number | null;
  cartera: CarteraCxp;
  monto: number;
  pagado: number;
  retencion: number;
  saldo: number;
  pendiente: number;
  estado: EstadoCxp;
  /** Estado guardado de la cuota (PENDIENTE, PARCIAL, PAGADA, ANULADA). PAGADA bloquea la edición. */
  estadoCuota: string;
}

/** Totales de todo el conjunto filtrado (no de la página). */
export interface TotalesCxp {
  cuota: number;
  pagado: number;
  retencion: number;
  saldo: number;
  pendiente: number;
}

/** Filtros de la cartera tal como viajan en la URL de la tabla (nombres del backend). */
export interface ConsultaCarteraCxp {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  /** JSON del filtro avanzado; el backend lo valida con su lista blanca. */
  filters?: string;
  proveedorId?: number;
  tipoDocumento?: TipoDocumentoCxp;
  cartera?: CarteraCxp;
  estado?: EstadoCxp;
  emisionDesde?: string;
  emisionHasta?: string;
  venceDesde?: string;
  venceHasta?: string;
  soloVencidas?: boolean;
}

export interface ListadoCarteraCxp {
  items: CuotaCxp[];
  total: number;
  page: number;
  size: number;
  totales: TotalesCxp;
}

/** Proveedor para el buscador de filtros (solo lo necesario). */
export interface ProveedorCxp {
  id: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
}

export interface CabeceraCxp {
  tipoDocumento: TipoDocumentoCxp;
  documentoId: number;
  numeroDocumento: string;
  fechaEmision: string;
  fechaVencimiento: string | null;
  total: number;
  estado: string;
  tipoCredito: string | null;
  periodicidad: string | null;
  proveedor: ProveedorCxp;
}

export interface KpisCxp {
  total: number;
  pagado: number;
  retencion: number;
  saldo: number;
  /** Saldo de las cuotas vencidas (VENCIDO). */
  pendiente: number;
  cuotas: number;
  cuotasVencidas: number;
  cuotasPagadas: number;
  estadoCartera: EstadoCxp;
}

/** Pago que afecta una cuota. `pagoId` abre el pago en /pagos?pago=ID. */
export interface PagoAplicadoCxp {
  cuotaId: number;
  referencia: string;
  fecha: string;
  monto: number;
  estado: string;
  pagoId?: number | null;
  /** PAGO o NOTA_CREDITO (en NOTA_CREDITO, pagoId es el id de la nota de crédito). */
  tipo?: string | null;
}

/** Cambio de monto o fecha de una cuota (historial del cronograma). */
export interface CambioCxp {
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
export interface FilaAuditoriaCxp {
  cuotaId: number;
  tipoDocumento: TipoDocumentoCxp;
  numeroDocumento: string | null;
  numeroCuota: number;
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface ListadoAuditoriaCxp {
  items: FilaAuditoriaCxp[];
  total: number;
  page: number;
  size: number;
}

export interface DocumentoCxp {
  cabecera: CabeceraCxp;
  kpis: KpisCxp;
  /** False si el documento está anulado o no tiene cuotas editables. */
  editable: boolean;
  cuotas: CuotaCxp[];
  pagosAplicados: PagoAplicadoCxp[];
  cambios: CambioCxp[];
  auditoria: FilaAuditoriaCxp[];
}

/** Edición de una cuota. Monto y fecha van null si no cambian (el backend exige al menos uno). */
export interface CambioCronogramaCxp {
  cuotaId: number;
  monto: string | null;
  fechaVencimiento: string | null;
}
