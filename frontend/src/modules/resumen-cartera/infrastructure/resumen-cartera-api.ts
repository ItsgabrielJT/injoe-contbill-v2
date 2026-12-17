import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  ConsultaResumen,
  CuotaPendienteEstadoCuenta,
  EstadoCuenta,
  FilaResumen,
  ListadoResumen,
  MovimientoEstadoCuenta,
  TerceroEstadoCuenta,
  TipoTercero,
  TotalesResumen,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/resumen-cartera). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/resumen-cartera";

interface FilaResumenDto {
  tercero_id: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
  documentos: number;
  cuotas: number;
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  por_vencer: NumericoDto;
  vencido_1_30: NumericoDto;
  vencido_31_60: NumericoDto;
  vencido_61_90: NumericoDto;
  vencido_mas_90: NumericoDto;
}

interface TotalesResumenDto {
  documentos: number;
  cuotas: number;
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  por_vencer: NumericoDto;
  vencido_1_30: NumericoDto;
  vencido_31_60: NumericoDto;
  vencido_61_90: NumericoDto;
  vencido_mas_90: NumericoDto;
}

interface ListadoResumenDto {
  data: FilaResumenDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesResumenDto;
}

interface TerceroEstadoDto {
  tipo: string;
  id: number;
  nombre: string;
  identificacion: string;
  telefono: string | null;
  correo: string | null;
}

interface MovimientoDto {
  fecha: string;
  tipo: string;
  comprobante: string;
  detalle: string;
  cargo: NumericoDto;
  abono: NumericoDto;
  saldo: NumericoDto;
  documento_tipo?: string | null;
  documento_id?: number | null;
}

interface CuotaPendienteDto {
  id: number;
  tipo_documento: string;
  documento_id: number;
  numero_documento: string | null;
  numero_cuota: number;
  fecha_vencimiento: string;
  monto: NumericoDto;
  retencion: NumericoDto;
  pagado: NumericoDto;
  saldo: NumericoDto;
  dias: number | null;
  cartera: string;
}

interface EstadoCuentaDto {
  tercero: TerceroEstadoDto;
  fecha_desde: string | null;
  fecha_hasta: string;
  generado_en: string;
  saldo_inicial: NumericoDto;
  cargos: NumericoDto;
  abonos: NumericoDto;
  saldo_final: NumericoDto;
  saldo_pendiente_cuotas: NumericoDto;
  movimientos: MovimientoDto[];
  cuotas_pendientes: CuotaPendienteDto[];
}

function aNumero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(valor);
  return Number.isFinite(numero) ? numero : 0;
}

function aNumeroOpcional(valor: NumericoDto): number | null {
  return valor === null || valor === undefined || valor === "" ? null : aNumero(valor);
}

function aFila(dto: FilaResumenDto): FilaResumen {
  return {
    terceroId: dto.tercero_id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
    documentos: dto.documentos,
    cuotas: dto.cuotas,
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumeroOpcional(dto.retencion),
    saldo: aNumero(dto.saldo),
    porVencer: aNumero(dto.por_vencer),
    vencido1_30: aNumero(dto.vencido_1_30),
    vencido31_60: aNumero(dto.vencido_31_60),
    vencido61_90: aNumero(dto.vencido_61_90),
    vencidoMas90: aNumero(dto.vencido_mas_90),
  };
}

function aTotales(dto: TotalesResumenDto): TotalesResumen {
  return {
    documentos: dto.documentos,
    cuotas: dto.cuotas,
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumeroOpcional(dto.retencion),
    saldo: aNumero(dto.saldo),
    porVencer: aNumero(dto.por_vencer),
    vencido1_30: aNumero(dto.vencido_1_30),
    vencido31_60: aNumero(dto.vencido_31_60),
    vencido61_90: aNumero(dto.vencido_61_90),
    vencidoMas90: aNumero(dto.vencido_mas_90),
  };
}

function aTercero(dto: TerceroEstadoDto): TerceroEstadoCuenta {
  return {
    tipo: dto.tipo,
    id: dto.id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
  };
}

function aMovimiento(dto: MovimientoDto): MovimientoEstadoCuenta {
  return {
    fecha: dto.fecha,
    tipo: dto.tipo,
    comprobante: dto.comprobante,
    detalle: dto.detalle,
    cargo: aNumero(dto.cargo),
    abono: aNumero(dto.abono),
    saldo: aNumero(dto.saldo),
    documentoTipo: dto.documento_tipo ?? null,
    documentoId: dto.documento_id ?? null,
  };
}

function aCuotaPendiente(dto: CuotaPendienteDto): CuotaPendienteEstadoCuenta {
  return {
    id: dto.id,
    tipoDocumento: dto.tipo_documento,
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
    retencion: aNumero(dto.retencion),
    pagado: aNumero(dto.pagado),
    saldo: aNumero(dto.saldo),
    dias: dto.dias,
    cartera: dto.cartera,
  };
}

function aEstadoCuenta(dto: EstadoCuentaDto): EstadoCuenta {
  return {
    tercero: aTercero(dto.tercero),
    fechaDesde: dto.fecha_desde,
    fechaHasta: dto.fecha_hasta,
    generadoEn: dto.generado_en,
    saldoInicial: aNumero(dto.saldo_inicial),
    cargos: aNumero(dto.cargos),
    abonos: aNumero(dto.abonos),
    saldoFinal: aNumero(dto.saldo_final),
    saldoPendienteCuotas: aNumero(dto.saldo_pendiente_cuotas),
    movimientos: dto.movimientos.map(aMovimiento),
    cuotasPendientes: dto.cuotas_pendientes.map(aCuotaPendiente),
  };
}

/** Ruta del export según el tipo de tercero (la tabla le pasa el endpoint a ExportButtons). */
export function resumenExportarEndpoint(tipo: TipoTercero): string {
  return `${RUTA}/${tipo}/exportar`;
}

/** Parámetros de listado con los nombres que espera el backend. */
function parametrosListado(consulta: ConsultaResumen): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    solo_con_saldo: consulta.soloConSaldo ? "true" : "false",
    fecha_corte: consulta.fechaCorte,
  };
}

async function listar(tipo: TipoTercero, consulta: ConsultaResumen): Promise<ListadoResumen> {
  const dto = await httpClient<ListadoResumenDto>(`${RUTA}/${tipo}`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotales(dto.totales),
  };
}

async function obtenerEstadoCuenta(tipo: TipoTercero, terceroId: number, fechaDesde: string, fechaHasta: string): Promise<EstadoCuenta> {
  const dto = await httpClient<EstadoCuentaDto>(`${RUTA}/${tipo}/${terceroId}/estado-cuenta`, {
    params: { fecha_desde: fechaDesde, fecha_hasta: fechaHasta, formato: "json" },
  });
  return aEstadoCuenta(dto);
}

/** PDF del estado de cuenta (descarga). */
async function descargarEstadoCuentaPdf(tipo: TipoTercero, terceroId: number, fechaDesde: string, fechaHasta: string): Promise<void> {
  await httpDescargar(`${RUTA}/${tipo}/${terceroId}/estado-cuenta`, {
    params: { fecha_desde: fechaDesde, fecha_hasta: fechaHasta, formato: "pdf" },
  });
}

export const resumenCarteraApi = {
  listar,
  obtenerEstadoCuenta,
  descargarEstadoCuentaPdf,
};
