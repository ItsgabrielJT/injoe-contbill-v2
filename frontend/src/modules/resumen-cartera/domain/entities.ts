/* Tipos de dominio del resumen de cartera (clientes y proveedores). Camel case; los DTO snake_case viven en infrastructure. */

/** Tipo de tercero: clientes (cartera por cobrar) o proveedores (cartera por pagar). */
export type TipoTercero = "clientes" | "proveedores";

/** Tramo de antigüedad de una cuota pendiente (lo calcula el backend). */
export type TramoCartera = "POR_VENCER" | "1_30" | "31_60" | "61_90" | "MAS_90";

/** Fila del resumen: un tercero con sus totales de documentos y tramos de antigüedad. */
export interface FilaResumen {
  terceroId: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
  documentos: number;
  cuotas: number;
  total: number;
  pagado: number;
  /** Solo proveedores; null en clientes. */
  retencion: number | null;
  saldo: number;
  porVencer: number;
  vencido1_30: number;
  vencido31_60: number;
  vencido61_90: number;
  vencidoMas90: number;
}

/** Totales del conjunto filtrado (no de la página). */
export interface TotalesResumen {
  documentos: number;
  cuotas: number;
  total: number;
  pagado: number;
  /** Solo proveedores; null en clientes. */
  retencion: number | null;
  saldo: number;
  porVencer: number;
  vencido1_30: number;
  vencido31_60: number;
  vencido61_90: number;
  vencidoMas90: number;
}

export interface ListadoResumen {
  items: FilaResumen[];
  total: number;
  page: number;
  size: number;
  totales: TotalesResumen;
}

/** Consulta del listado. Fechas "YYYY-MM-DD". */
export interface ConsultaResumen {
  page: number;
  size: number;
  search?: string;
  sort?: string;
  filters?: string;
  soloConSaldo: boolean;
  fechaCorte: string;
}

/** Tercero del estado de cuenta. */
export interface TerceroEstadoCuenta {
  tipo: string;
  id: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
}

/** Movimiento cronológico con saldo corrido. documentoTipo y documentoId son null si el backend no los envía. */
export interface MovimientoEstadoCuenta {
  fecha: string;
  tipo: string;
  comprobante: string;
  detalle: string;
  cargo: number;
  abono: number;
  saldo: number;
  documentoTipo: string | null;
  documentoId: number | null;
}

/** Cuota con saldo a la fecha de corte del estado de cuenta. */
export interface CuotaPendienteEstadoCuenta {
  id: number;
  tipoDocumento: string;
  documentoId: number;
  numeroDocumento: string | null;
  numeroCuota: number;
  fechaVencimiento: string;
  monto: number;
  retencion: number;
  pagado: number;
  saldo: number;
  dias: number | null;
  cartera: string;
}

export interface EstadoCuenta {
  tercero: TerceroEstadoCuenta;
  fechaDesde: string | null;
  fechaHasta: string;
  generadoEn: string;
  saldoInicial: number;
  cargos: number;
  abonos: number;
  saldoFinal: number;
  saldoPendienteCuotas: number;
  movimientos: MovimientoEstadoCuenta[];
  cuotasPendientes: CuotaPendienteEstadoCuenta[];
}
