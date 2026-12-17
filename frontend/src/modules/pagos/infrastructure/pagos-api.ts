import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AnulacionPago,
  AuditoriaPago,
  CuentaBancariaOpcion,
  CuotaAfectadaPago,
  CuotaPendientePago,
  DetallePago,
  EstadoPago,
  FilaAuditoriaPago,
  FilaPago,
  FormaPagada,
  FormaPagoOpcion,
  ConsultaPagos,
  ListadoAuditoriaPagos,
  ListadoPagos,
  PagoCreado,
  PagoInput,
  ProveedorOpcionPago,
  TipoDocumentoPago,
  TotalesPagos,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/pagos y catálogos). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/pagos";
const TAMANIO_LISTA_CATALOGO = 200;
const TAMANIO_LISTA_PROVEEDORES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const PAGOS_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface FilaPagoDto {
  id: number;
  numero: number;
  numero_pago: number;
  proveedor: { id: number; nombre: string; identificacion: string; correo: string | null };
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

interface ListaPagosDto {
  data: FilaPagoDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesDto;
}

interface FilaAuditoriaDto {
  pago_id: number;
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

interface DetallePagoDto {
  id: number;
  numero: number;
  proveedor: { id: number; nombre: string; identificacion: string };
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
  proveedor_id: number;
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

interface PagoCreadoDto {
  id: number;
  numero: number;
  total: NumericoDto;
  estado: string;
}

interface ListaProveedoresDto {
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

function aTotales(dto: TotalesDto): TotalesPagos {
  return { total: aNumero(dto.total), pagado: aNumero(dto.pagado), retencion: aNumero(dto.retencion) };
}

function aFila(dto: FilaPagoDto): FilaPago {
  return {
    id: dto.id,
    numero: dto.numero,
    proveedor: {
      id: dto.proveedor.id,
      nombre: dto.proveedor.nombre,
      identificacion: dto.proveedor.identificacion,
      correo: dto.proveedor.correo,
    },
    fecha: dto.fecha,
    estado: dto.estado as EstadoPago,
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

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaPago {
  return {
    pagoId: dto.pago_id,
    numero: dto.numero,
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aForma(dto: FormaDto): FormaPagada {
  return {
    id: dto.id,
    formaPago: dto.forma_pago,
    cuentaBancaria: dto.cuenta_bancaria,
    numeroDocumento: dto.numero_documento,
    monto: aNumero(dto.monto),
    vigente: dto.vigente,
  };
}

function aCuotaAfectada(dto: CuotaAfectadaDto): CuotaAfectadaPago {
  return {
    cuotaId: dto.cuota_id,
    tipoDocumento: dto.tipo_documento as TipoDocumentoPago,
    documentoId: dto.documento.id,
    numeroDocumento: dto.documento.numero,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
  };
}

function aAuditoria(dto: AuditoriaDto): AuditoriaPago {
  return {
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aAnulacion(dto: AnulacionDto | null): AnulacionPago | null {
  return dto ? { motivo: dto.motivo, usuario: dto.usuario, fecha: dto.fecha } : null;
}

function aDetalle(dto: DetallePagoDto): DetallePago {
  return {
    id: dto.id,
    numero: dto.numero,
    proveedor: { id: dto.proveedor.id, nombre: dto.proveedor.nombre, identificacion: dto.proveedor.identificacion },
    fecha: dto.fecha,
    descripcion: dto.descripcion,
    estado: dto.estado as EstadoPago,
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

function aCuotaPendiente(dto: CuotaPendienteDto): CuotaPendientePago {
  return {
    id: dto.id,
    proveedorId: dto.proveedor_id,
    tipoDocumento: dto.tipo_documento as TipoDocumentoPago,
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
function parametrosListado(consulta: ConsultaPagos): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    estado: consulta.estado,
    proveedor_id: consulta.proveedorId,
    forma_pago_id: consulta.formaPagoId,
    cuenta_bancaria_id: consulta.cuentaBancariaId,
    fecha_desde: consulta.fechaDesde,
    fecha_hasta: consulta.fechaHasta,
  };
}

/** Cuerpo del alta (snake_case). Montos como texto para no perder centavos. */
function aBodyPago(input: PagoInput): Record<string, unknown> {
  return {
    proveedor_id: input.proveedorId,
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

async function listarPagos(consulta: ConsultaPagos): Promise<ListadoPagos> {
  const dto = await httpClient<ListaPagosDto>(`${RUTA}`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotales(dto.totales),
  };
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaPagos> {
  const dto = await httpClient<ListaAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return { items: dto.data.map(aFilaAuditoria), total: dto.total, page: dto.page, size: dto.size };
}

async function obtenerPago(id: number): Promise<DetallePago> {
  return aDetalle(await httpClient<DetallePagoDto>(`${RUTA}/${id}`));
}

async function cuotasPendientes(proveedorId: number): Promise<CuotaPendientePago[]> {
  const dto = await httpClient<CuotaPendienteDto[]>(`${RUTA}/cuotas-pendientes`, {
    params: { proveedor_id: proveedorId },
  });
  return dto.map(aCuotaPendiente);
}

async function crearPago(input: PagoInput): Promise<PagoCreado> {
  const dto = await httpClient<PagoCreadoDto>(`${RUTA}`, { method: "POST", body: aBodyPago(input) });
  return { id: dto.id, numero: dto.numero, total: aNumero(dto.total), estado: dto.estado as EstadoPago };
}

async function anularPago(id: number, motivo: string): Promise<DetallePago> {
  return aDetalle(await httpClient<DetallePagoDto>(`${RUTA}/${id}/anular`, { method: "POST", body: { motivo } }));
}

/** PDF del comprobante de pago (descarga). */
async function descargarPdf(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/pdf`);
}

/** Proveedores para el selector (búsqueda remota). Nombre: razón social o nombres. */
async function buscarProveedores(search: string): Promise<ProveedorOpcionPago[]> {
  const dto = await httpClient<ListaProveedoresDto>("/proveedores/", {
    params: { search, page: 1, size: TAMANIO_LISTA_PROVEEDORES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
  }));
}

/** Formas de pago que aplican a compra. */
async function listarFormasPago(): Promise<FormaPagoOpcion[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; codigo: string; nombre: string; aplica_compra?: boolean }>>(
    "/formas-pago/",
  );
  return dto.data
    .filter((item) => item.aplica_compra !== false)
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

export const pagosApi = {
  listarPagos,
  listarAuditoria,
  obtenerPago,
  cuotasPendientes,
  crearPago,
  anularPago,
  descargarPdf,
  buscarProveedores,
  listarFormasPago,
  listarCuentasBancarias,
};
