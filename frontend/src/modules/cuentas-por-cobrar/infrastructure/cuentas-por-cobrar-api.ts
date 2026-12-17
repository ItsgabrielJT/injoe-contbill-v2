import { httpClient, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  CabeceraCxc,
  CambioCronogramaCxc,
  CambioCxc,
  ClienteCxc,
  CobroAplicadoCxc,
  ConsultaCarteraCxc,
  CuotaCxc,
  DocumentoCxc,
  DocumentoRefCxc,
  FilaAuditoriaCxc,
  KpisCxc,
  ListadoAuditoriaCxc,
  ListadoCarteraCxc,
  ResultadoAnterioresCxc,
  TotalesCxc,
  VistaPreviaAnterioresCxc,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/cuentas-por-cobrar). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/cuentas-por-cobrar";
const TAMANIO_LISTA_CLIENTES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const CXC_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface CuotaDto {
  id: number;
  cliente_id: number;
  nombre: string;
  identificacion: string;
  tipo_identificacion: string;
  telefono: string | null;
  correo: string | null;
  tipo_documento: string;
  documento_id: number;
  numero_documento: string | null;
  numero_recibo: string | null;
  total_documento: NumericoDto;
  numero_cuota: number;
  fecha_emision: string;
  fecha_vencimiento: string;
  dias: number | null;
  cartera: string;
  monto: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  pendiente: NumericoDto;
  estado: string;
  estado_cuota: string;
}

interface TotalesDto {
  cuota: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  pendiente: NumericoDto;
}

interface ListadoCuentasDto {
  data: CuotaDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesDto;
}

interface ClienteDto {
  id: number;
  nombre: string;
  identificacion: string;
  tipo_identificacion: string;
  telefono: string | null;
  correo: string | null;
}

interface CabeceraDto {
  tipo_documento: string;
  documento_id: number;
  numero_documento: string;
  fecha_emision: string;
  fecha_vencimiento: string | null;
  total: NumericoDto;
  estado: string;
  tipo_credito: string | null;
  periodicidad: string | null;
  cliente: ClienteDto;
}

interface KpisDto {
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  pendiente: NumericoDto;
  cuotas: number;
  cuotas_vencidas: number;
  cuotas_pagadas: number;
  estado_cartera: string;
}

interface CobroAplicadoDto {
  cuota_id: number;
  referencia: string;
  fecha: string;
  monto: NumericoDto;
  estado: string;
  cobro_id: number;
  numero: number;
  numero_cuota: number;
}

interface CambioDto {
  id: number;
  numero_cuota: number;
  campo: string;
  valor_anterior: string | null;
  valor_nuevo: string | null;
  cambiado_por: string | null;
  cambiado_en: string;
}

interface FilaAuditoriaDto {
  cuota_id: number;
  tipo_documento: string;
  numero_documento: string | null;
  numero_cuota: number;
  creado_por: string | null;
  creado_en: string | null;
  actualizado_por: string | null;
  actualizado_en: string | null;
  eliminado_por: string | null;
  eliminado_en: string | null;
}

interface DocumentoDto {
  cabecera: CabeceraDto;
  kpis: KpisDto;
  editable: boolean;
  cuotas: CuotaDto[];
  cobros_aplicados: CobroAplicadoDto[];
  cambios: CambioDto[];
  auditoria: FilaAuditoriaDto[];
}

interface ListadoAuditoriaDto {
  data: FilaAuditoriaDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

interface VistaPreviaDto {
  cantidad: number;
  total: NumericoDto;
}

interface ResultadoAnterioresDto {
  creadas: number;
  total: NumericoDto;
}

interface ListaClientesDto {
  data: Array<{
    id: number;
    nombres: string;
    razon_social: string | null;
    identificacion: string;
    telefono: string | null;
    correo: string | null;
  }>;
}

function aNumero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(valor);
  return Number.isFinite(numero) ? numero : 0;
}

function aNumeroOpcional(valor: NumericoDto): number | null {
  return valor === null || valor === undefined || valor === "" ? null : aNumero(valor);
}

function aCuota(dto: CuotaDto): CuotaCxc {
  return {
    id: dto.id,
    clienteId: dto.cliente_id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    tipoIdentificacion: dto.tipo_identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
    tipoDocumento: dto.tipo_documento as CuotaCxc["tipoDocumento"],
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    numeroRecibo: dto.numero_recibo,
    totalDocumento: aNumeroOpcional(dto.total_documento),
    numeroCuota: dto.numero_cuota,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    dias: dto.dias,
    cartera: dto.cartera as CuotaCxc["cartera"],
    monto: aNumero(dto.monto),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
    estado: dto.estado as CuotaCxc["estado"],
    estadoCuota: dto.estado_cuota,
  };
}

function aTotales(dto: TotalesDto): TotalesCxc {
  return {
    cuota: aNumero(dto.cuota),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
  };
}

function aCliente(dto: ClienteDto): ClienteCxc {
  return {
    id: dto.id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
  };
}

function aCabecera(dto: CabeceraDto): CabeceraCxc {
  return {
    tipoDocumento: dto.tipo_documento as CabeceraCxc["tipoDocumento"],
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    total: aNumero(dto.total),
    estado: dto.estado,
    tipoCredito: dto.tipo_credito,
    periodicidad: dto.periodicidad,
    cliente: aCliente(dto.cliente),
  };
}

function aKpis(dto: KpisDto): KpisCxc {
  return {
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
    cuotas: dto.cuotas,
    cuotasVencidas: dto.cuotas_vencidas,
    cuotasPagadas: dto.cuotas_pagadas,
    estadoCartera: dto.estado_cartera as KpisCxc["estadoCartera"],
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaCxc {
  return {
    cuotaId: dto.cuota_id,
    tipoDocumento: dto.tipo_documento as FilaAuditoriaCxc["tipoDocumento"],
    numeroDocumento: dto.numero_documento,
    numeroCuota: dto.numero_cuota,
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aCobroAplicado(dto: CobroAplicadoDto): CobroAplicadoCxc {
  return {
    cuotaId: dto.cuota_id,
    referencia: dto.referencia,
    fecha: dto.fecha,
    monto: aNumero(dto.monto),
    estado: dto.estado,
    cobroId: dto.cobro_id,
    numero: dto.numero,
    numeroCuota: dto.numero_cuota,
  };
}

function aCambio(dto: CambioDto): CambioCxc {
  return {
    id: dto.id,
    numeroCuota: dto.numero_cuota,
    campo: dto.campo,
    valorAnterior: dto.valor_anterior,
    valorNuevo: dto.valor_nuevo,
    cambiadoPor: dto.cambiado_por,
    cambiadoEn: dto.cambiado_en,
  };
}

function aDocumento(dto: DocumentoDto): DocumentoCxc {
  return {
    cabecera: aCabecera(dto.cabecera),
    kpis: aKpis(dto.kpis),
    editable: dto.editable,
    cuotas: dto.cuotas.map(aCuota),
    cobrosAplicados: dto.cobros_aplicados.map(aCobroAplicado),
    cambios: dto.cambios.map(aCambio),
    auditoria: dto.auditoria.map(aFilaAuditoria),
  };
}

function rutaDocumento(ref: DocumentoRefCxc): string {
  return `${RUTA}/documentos/${ref.tipo}/${ref.id}`;
}

/** Parámetros de consulta con los nombres que espera el backend. */
function parametrosListado(consulta: ConsultaCarteraCxc): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    cliente_id: consulta.clienteId,
    cartera: consulta.cartera,
    estado: consulta.estado,
    emision_desde: consulta.emisionDesde,
    emision_hasta: consulta.emisionHasta,
    vence_desde: consulta.venceDesde,
    vence_hasta: consulta.venceHasta,
    solo_vencidas: consulta.soloVencidas ? true : undefined,
  };
}

async function listarCartera(consulta: ConsultaCarteraCxc): Promise<ListadoCarteraCxc> {
  const dto = await httpClient<ListadoCuentasDto>(RUTA, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aCuota),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotales(dto.totales),
  };
}

async function obtenerDocumento(ref: DocumentoRefCxc): Promise<DocumentoCxc> {
  const dto = await httpClient<DocumentoDto>(rutaDocumento(ref));
  return aDocumento(dto);
}

/** PUT de una cuota: el backend recalcula en cascada y devuelve el documento completo. */
async function editarCuota(ref: DocumentoRefCxc, cambio: CambioCronogramaCxc): Promise<DocumentoCxc> {
  const dto = await httpClient<DocumentoDto>(`${rutaDocumento(ref)}/cronograma`, {
    method: "PUT",
    body: {
      cuota_id: cambio.cuotaId,
      monto: cambio.monto,
      fecha_vencimiento: cambio.fechaVencimiento,
    },
  });
  return aDocumento(dto);
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaCxc> {
  const dto = await httpClient<ListadoAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return {
    items: dto.data.map(aFilaAuditoria),
    total: dto.total,
    page: dto.page,
    size: dto.size,
  };
}

/** Clientes para el filtro del listado y el modal de anteriores (búsqueda remota). Nombre: razón social o nombres. */
async function buscarClientes(search: string): Promise<ClienteCxc[]> {
  const dto = await httpClient<ListaClientesDto>("/clientes/", {
    params: { search, page: 1, size: TAMANIO_LISTA_CLIENTES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
    telefono: item.telefono,
    correo: item.correo,
  }));
}

/** Vista previa de GENERAR CUENTAS ANTERIORES (todo el negocio o un cliente). */
async function vistaPreviaAnteriores(clienteId: number | null): Promise<VistaPreviaAnterioresCxc> {
  const dto = await httpClient<VistaPreviaDto>(`${RUTA}/anteriores/vista-previa`, {
    params: { cliente_id: clienteId ?? undefined },
  });
  return { cantidad: dto.cantidad, total: aNumero(dto.total) };
}

/** Genera las cuentas anteriores. Idempotente en backend: no duplica cuotas. */
async function generarAnteriores(clienteId: number | null): Promise<ResultadoAnterioresCxc> {
  const dto = await httpClient<ResultadoAnterioresDto>(`${RUTA}/anteriores`, {
    method: "POST",
    body: { cliente_id: clienteId },
  });
  return { creadas: dto.creadas, total: aNumero(dto.total) };
}

export const cuentasPorCobrarApi = {
  listarCartera,
  obtenerDocumento,
  editarCuota,
  listarAuditoria,
  buscarClientes,
  vistaPreviaAnteriores,
  generarAnteriores,
};
