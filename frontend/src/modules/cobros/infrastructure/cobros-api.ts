import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AnulacionCobro,
  AuditoriaCobro,
  ClienteOpcionCobro,
  ConsultaCobros,
  CobroCreado,
  CobroInput,
  CuentaBancariaOpcion,
  CuotaAfectadaCobro,
  CuotaPendienteCobro,
  DetalleCobro,
  EstadoCobro,
  FilaAuditoriaCobro,
  FilaCobro,
  FormaCobrada,
  FormaCobroOpcion,
  ListadoAuditoriaCobros,
  ListadoCobros,
  TipoDocumentoCobro,
  TotalesCobros,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/cobros y catálogos). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/cobros";
const TAMANIO_LISTA_CATALOGO = 200;
const TAMANIO_LISTA_CLIENTES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const COBROS_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface FilaCobroDto {
  id: number;
  numero: number;
  numero_cobro: number;
  cliente: { id: number; nombre: string; identificacion: string; correo: string | null };
  fecha: string;
  estado: string;
  descripcion: string | null;
  documentos: string;
  formas: string;
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  creado_por: string | null;
  procesado_por: string | null;
  creado_en: string | null;
  procesado_en: string | null;
}

interface TotalesDto {
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
}

interface ListaCobrosDto {
  data: FilaCobroDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesDto;
}

interface FilaAuditoriaDto {
  cobro_id: number;
  numero: number;
  creado_por: string | null;
  creado_en: string | null;
  actualizado_por: string | null;
  actualizado_en: string | null;
  eliminado_por: string | null;
  eliminado_en: string | null;
}

interface ListaAuditoriaDto {
  data: FilaAuditoriaDto[];
  total: number;
  page: number;
  size: number;
}

interface FormaDto {
  id: number;
  forma_pago: { id: number; codigo: string; nombre: string };
  cuenta_bancaria: { id: number; banco: string | null; numero: string | null } | null;
  numero_documento: string;
  monto: NumericoDto;
  vigente: boolean;
}

interface CuotaAfectadaDto {
  cuota_id: number;
  tipo_documento: string;
  documento: { id: number; numero: string | null };
  numero_cuota: number;
  fecha_vencimiento: string;
  monto: NumericoDto;
}

interface AnulacionDto {
  motivo: string;
  usuario: string | null;
  fecha: string | null;
}

interface AuditoriaDto {
  creado_por: string | null;
  creado_en: string | null;
  actualizado_por: string | null;
  actualizado_en: string | null;
  eliminado_por: string | null;
  eliminado_en: string | null;
}

interface DetalleCobroDto {
  id: number;
  numero: number;
  numero_cobro: number;
  cliente: { id: number; nombre: string; identificacion: string };
  fecha: string;
  descripcion: string | null;
  estado: string;
  total: NumericoDto;
  procesado: { en: string | null; por: string | null };
  formas: FormaDto[];
  cuotas: CuotaAfectadaDto[];
  trazabilidad: string[];
  anulacion: AnulacionDto | null;
  auditoria: AuditoriaDto;
  banderas: { puede_anular: boolean };
}

interface CuotaPendienteDto {
  id: number;
  cliente_id: number;
  tipo_documento: string;
  documento_id: number;
  numero_documento: string | null;
  numero_cuota: number;
  fecha_vencimiento: string;
  monto: NumericoDto;
  retencion: NumericoDto;
  pagado: NumericoDto;
  saldo: NumericoDto;
  estado: string;
}

interface CobroCreadoDto {
  id: number;
  numero: number;
  total: NumericoDto;
  estado: string;
}

interface ListaClientesDto {
  data: Array<{ id: number; nombres: string; razon_social: string | null; identificacion: string }>;
}

interface ListaCatalogoDto<T> {
  data: T[];
}

function aNumero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(String(valor).trim());
  return Number.isFinite(numero) ? numero : 0;
}

function aTotales(dto: TotalesDto): TotalesCobros {
  return { total: aNumero(dto.total), pagado: aNumero(dto.pagado), retencion: aNumero(dto.retencion) };
}

function aFila(dto: FilaCobroDto): FilaCobro {
  return {
    id: dto.id,
    numero: dto.numero,
    cliente: {
      id: dto.cliente.id,
      nombre: dto.cliente.nombre,
      identificacion: dto.cliente.identificacion,
      correo: dto.cliente.correo,
    },
    fecha: dto.fecha,
    estado: dto.estado as EstadoCobro,
    descripcion: dto.descripcion,
    documentos: dto.documentos,
    formas: dto.formas,
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    creadoPor: dto.creado_por,
    procesadoPor: dto.procesado_por,
    creadoEn: dto.creado_en,
    procesadoEn: dto.procesado_en,
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaCobro {
  return {
    cobroId: dto.cobro_id,
    numero: dto.numero,
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aForma(dto: FormaDto): FormaCobrada {
  return {
    id: dto.id,
    formaPago: dto.forma_pago,
    cuentaBancaria: dto.cuenta_bancaria,
    numeroDocumento: dto.numero_documento,
    monto: aNumero(dto.monto),
    vigente: dto.vigente,
  };
}

function aCuotaAfectada(dto: CuotaAfectadaDto): CuotaAfectadaCobro {
  return {
    cuotaId: dto.cuota_id,
    tipoDocumento: dto.tipo_documento as TipoDocumentoCobro,
    documentoId: dto.documento.id,
    numeroDocumento: dto.documento.numero,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
  };
}

function aAuditoria(dto: AuditoriaDto): AuditoriaCobro {
  return {
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aAnulacion(dto: AnulacionDto | null): AnulacionCobro | null {
  return dto ? { motivo: dto.motivo, usuario: dto.usuario, fecha: dto.fecha } : null;
}

function aDetalle(dto: DetalleCobroDto): DetalleCobro {
  return {
    id: dto.id,
    numero: dto.numero,
    cliente: { id: dto.cliente.id, nombre: dto.cliente.nombre, identificacion: dto.cliente.identificacion },
    fecha: dto.fecha,
    descripcion: dto.descripcion,
    estado: dto.estado as EstadoCobro,
    total: aNumero(dto.total),
    procesadoEn: dto.procesado.en,
    procesadoPor: dto.procesado.por,
    formas: dto.formas.map(aForma),
    cuotas: dto.cuotas.map(aCuotaAfectada),
    trazabilidad: dto.trazabilidad,
    anulacion: aAnulacion(dto.anulacion),
    auditoria: aAuditoria(dto.auditoria),
    banderas: { puedeAnular: dto.banderas.puede_anular },
  };
}

function aCuotaPendiente(dto: CuotaPendienteDto): CuotaPendienteCobro {
  return {
    id: dto.id,
    clienteId: dto.cliente_id,
    tipoDocumento: dto.tipo_documento as TipoDocumentoCobro,
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
    retencion: aNumero(dto.retencion),
    pagado: aNumero(dto.pagado),
    saldo: aNumero(dto.saldo),
    estado: dto.estado,
  };
}

/** Parámetros de consulta con los nombres que espera el backend. */
function parametrosListado(consulta: ConsultaCobros): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    estado: consulta.estado,
    cliente_id: consulta.clienteId,
    forma_pago_id: consulta.formaPagoId,
    cuenta_bancaria_id: consulta.cuentaBancariaId,
    fecha_desde: consulta.fechaDesde,
    fecha_hasta: consulta.fechaHasta,
  };
}

/** Cuerpo del alta (snake_case). Montos como texto para no perder centavos. */
function aBodyCobro(input: CobroInput): Record<string, unknown> {
  return {
    cliente_id: input.clienteId,
    fecha: input.fecha,
    descripcion: input.descripcion || null,
    cuotas_ids: input.cuotasIds,
    total: input.total,
    formas: input.formas.map((forma) => ({
      forma_pago_id: forma.formaPagoId,
      monto: forma.monto,
      cuenta_bancaria_id: forma.cuentaBancariaId,
      numero_documento: forma.numeroDocumento || null,
    })),
  };
}

async function listarCobros(consulta: ConsultaCobros): Promise<ListadoCobros> {
  const dto = await httpClient<ListaCobrosDto>(`${RUTA}`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotales(dto.totales),
  };
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaCobros> {
  const dto = await httpClient<ListaAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return { items: dto.data.map(aFilaAuditoria), total: dto.total, page: dto.page, size: dto.size };
}

async function obtenerCobro(id: number): Promise<DetalleCobro> {
  return aDetalle(await httpClient<DetalleCobroDto>(`${RUTA}/${id}`));
}

async function cuotasPendientes(clienteId: number): Promise<CuotaPendienteCobro[]> {
  const dto = await httpClient<CuotaPendienteDto[]>(`${RUTA}/cuotas-pendientes`, {
    params: { cliente_id: clienteId },
  });
  return dto.map(aCuotaPendiente);
}

async function crearCobro(input: CobroInput): Promise<CobroCreado> {
  const dto = await httpClient<CobroCreadoDto>(`${RUTA}`, { method: "POST", body: aBodyCobro(input) });
  return { id: dto.id, numero: dto.numero, total: aNumero(dto.total), estado: dto.estado as EstadoCobro };
}

async function anularCobro(id: number, motivo: string): Promise<DetalleCobro> {
  return aDetalle(await httpClient<DetalleCobroDto>(`${RUTA}/${id}/anular`, { method: "POST", body: { motivo } }));
}

/** PDF del comprobante de cobro (descarga). */
async function descargarPdf(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/pdf`);
}

/** Clientes para el selector (búsqueda remota). Nombre: razón social o nombres. */
async function buscarClientes(search: string): Promise<ClienteOpcionCobro[]> {
  const dto = await httpClient<ListaClientesDto>("/clientes/", {
    params: { search, page: 1, size: TAMANIO_LISTA_CLIENTES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
  }));
}

/** Formas de cobro que aplican a venta. */
async function listarFormasCobro(): Promise<FormaCobroOpcion[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; codigo: string; nombre: string; aplica_venta?: boolean }>>(
    "/formas-pago/",
  );
  return dto.data
    .filter((item) => item.aplica_venta !== false)
    .map((item) => ({ id: item.id, codigo: item.codigo, nombre: item.nombre }));
}

/** Cuentas bancarias activas para el selector. */
async function listarCuentasBancarias(): Promise<CuentaBancariaOpcion[]> {
  const dto = await httpClient<
    ListaCatalogoDto<{ id: number; banco_nombre: string | null; numero_cuenta: string; tipo: string }>
  >("/cuentas-bancarias/", { params: { activo: true, size: TAMANIO_LISTA_CATALOGO } });
  return dto.data.map((item) => ({
    id: item.id,
    banco: item.banco_nombre,
    numero: item.numero_cuenta,
    tipo: item.tipo,
  }));
}

export const cobrosApi = {
  listarCobros,
  listarAuditoria,
  obtenerCobro,
  cuotasPendientes,
  crearCobro,
  anularCobro,
  descargarPdf,
  buscarClientes,
  listarFormasCobro,
  listarCuentasBancarias,
};
