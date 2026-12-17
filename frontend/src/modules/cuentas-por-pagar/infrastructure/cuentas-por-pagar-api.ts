import { httpClient, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  CabeceraCxp,
  CambioCronogramaCxp,
  CambioCxp,
  ConsultaCarteraCxp,
  CuotaCxp,
  DocumentoCxp,
  DocumentoRefCxp,
  FilaAuditoriaCxp,
  KpisCxp,
  ListadoAuditoriaCxp,
  ListadoCarteraCxp,
  PagoAplicadoCxp,
  ProveedorCxp,
  TotalesCxp,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/cuentas-por-pagar). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/cuentas-por-pagar";
const TAMANIO_LISTA_PROVEEDORES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const CXP_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface CuotaDto {
  id: number;
  proveedor_id: number;
  nombre: string;
  identificacion: string;
  tipo_identificacion: string;
  telefono: string | null;
  correo: string | null;
  tipo_documento: string;
  documento_id: number;
  numero_documento: string | null;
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

interface ProveedorDto {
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
  proveedor: ProveedorDto;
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

interface PagoAplicadoDto {
  cuota_id: number;
  referencia: string;
  fecha: string;
  monto: NumericoDto;
  estado: string;
  pago_id?: number | null;
  tipo?: string | null;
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
  pagos_aplicados: PagoAplicadoDto[];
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

interface ListaProveedoresDto {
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

function aCuota(dto: CuotaDto): CuotaCxp {
  return {
    id: dto.id,
    proveedorId: dto.proveedor_id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    tipoIdentificacion: dto.tipo_identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
    tipoDocumento: dto.tipo_documento as CuotaCxp["tipoDocumento"],
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    totalDocumento: aNumeroOpcional(dto.total_documento),
    numeroCuota: dto.numero_cuota,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    dias: dto.dias,
    cartera: dto.cartera as CuotaCxp["cartera"],
    monto: aNumero(dto.monto),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
    estado: dto.estado as CuotaCxp["estado"],
    estadoCuota: dto.estado_cuota,
  };
}

function aTotales(dto: TotalesDto): TotalesCxp {
  return {
    cuota: aNumero(dto.cuota),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
  };
}

function aProveedor(dto: ProveedorDto): ProveedorCxp {
  return {
    id: dto.id,
    nombre: dto.nombre,
    identificacion: dto.identificacion,
    telefono: dto.telefono,
    correo: dto.correo,
  };
}

function aCabecera(dto: CabeceraDto): CabeceraCxp {
  return {
    tipoDocumento: dto.tipo_documento as CabeceraCxp["tipoDocumento"],
    documentoId: dto.documento_id,
    numeroDocumento: dto.numero_documento,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    total: aNumero(dto.total),
    estado: dto.estado,
    tipoCredito: dto.tipo_credito,
    periodicidad: dto.periodicidad,
    proveedor: aProveedor(dto.proveedor),
  };
}

function aKpis(dto: KpisDto): KpisCxp {
  return {
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    pendiente: aNumero(dto.pendiente),
    cuotas: dto.cuotas,
    cuotasVencidas: dto.cuotas_vencidas,
    cuotasPagadas: dto.cuotas_pagadas,
    estadoCartera: dto.estado_cartera as KpisCxp["estadoCartera"],
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaCxp {
  return {
    cuotaId: dto.cuota_id,
    tipoDocumento: dto.tipo_documento as FilaAuditoriaCxp["tipoDocumento"],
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

function aPagoAplicado(dto: PagoAplicadoDto): PagoAplicadoCxp {
  return {
    cuotaId: dto.cuota_id,
    referencia: dto.referencia,
    fecha: dto.fecha,
    monto: aNumero(dto.monto),
    estado: dto.estado,
    pagoId: dto.pago_id ?? null,
    tipo: dto.tipo ?? null,
  };
}

function aCambio(dto: CambioDto): CambioCxp {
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

function aDocumento(dto: DocumentoDto): DocumentoCxp {
  return {
    cabecera: aCabecera(dto.cabecera),
    kpis: aKpis(dto.kpis),
    editable: dto.editable,
    cuotas: dto.cuotas.map(aCuota),
    pagosAplicados: dto.pagos_aplicados.map(aPagoAplicado),
    cambios: dto.cambios.map(aCambio),
    auditoria: dto.auditoria.map(aFilaAuditoria),
  };
}

function rutaDocumento(ref: DocumentoRefCxp): string {
  return `${RUTA}/documentos/${ref.tipo}/${ref.id}`;
}

/** Parámetros de consulta con los nombres que espera el backend. */
function parametrosListado(consulta: ConsultaCarteraCxp): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    proveedor_id: consulta.proveedorId,
    tipo_documento: consulta.tipoDocumento,
    cartera: consulta.cartera,
    estado: consulta.estado,
    emision_desde: consulta.emisionDesde,
    emision_hasta: consulta.emisionHasta,
    vence_desde: consulta.venceDesde,
    vence_hasta: consulta.venceHasta,
    solo_vencidas: consulta.soloVencidas ? true : undefined,
  };
}

async function listarCartera(consulta: ConsultaCarteraCxp): Promise<ListadoCarteraCxp> {
  const dto = await httpClient<ListadoCuentasDto>(RUTA, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aCuota),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotales(dto.totales),
  };
}

async function obtenerDocumento(ref: DocumentoRefCxp): Promise<DocumentoCxp> {
  const dto = await httpClient<DocumentoDto>(rutaDocumento(ref));
  return aDocumento(dto);
}

/** PUT de una cuota: el backend recalcula en cascada y devuelve el documento completo. */
async function editarCuota(ref: DocumentoRefCxp, cambio: CambioCronogramaCxp): Promise<DocumentoCxp> {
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

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaCxp> {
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

/** Proveedores para el filtro del listado (búsqueda remota). Nombre: razón social o nombres. */
async function buscarProveedores(search: string): Promise<ProveedorCxp[]> {
  const dto = await httpClient<ListaProveedoresDto>("/proveedores/", {
    params: { search, page: 1, size: TAMANIO_LISTA_PROVEEDORES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
    telefono: item.telefono,
    correo: item.correo,
  }));
}

export const cuentasPorPagarApi = {
  listarCartera,
  obtenerDocumento,
  editarCuota,
  listarAuditoria,
  buscarProveedores,
};
