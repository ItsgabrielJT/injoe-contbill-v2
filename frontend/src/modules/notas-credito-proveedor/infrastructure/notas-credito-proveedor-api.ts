import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AnulacionNc,
  AsignacionNc,
  AuditoriaNc,
  BanderasNc,
  CompraDetalleNc,
  CompraOpcionNc,
  ConsultaNc,
  CuotaCompraNc,
  CuotaDescontadaNc,
  DetalleNc,
  FilaAuditoriaNc,
  FilaNc,
  ItemCompraNc,
  ItemNc,
  ListadoAuditoriaNc,
  ListadoNc,
  MovimientoNc,
  NotaCreditoInput,
  ProveedorOpcionNc,
  ReasignacionNc,
  TotalesDetalleNc,
  TotalesNc,
} from "../domain/entities";

/*
 * DTOs del contrato FastAPI de notas de crédito y del contrato HTTP de compras (solo lectura para el selector).
 * Viven solo en infraestructura. No se importa nada del módulo de compras: se consume su ruta pública.
 */

type NumericoDto = number | string | null | undefined;

const RUTA = "/notas-credito-proveedor";
const TAMANIO_LISTA_CATALOGO = 200;
const TAMANIO_LISTA_COMPRAS = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const NOTAS_CREDITO_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface FilaNcDto {
  id: number;
  numero: string;
  compra_id: number;
  compra_numero: string | null;
  proveedor_id: number;
  proveedor_nombre: string;
  proveedor_identificacion: string;
  fecha_emision: string;
  numero_autorizacion: string | null;
  tipo: string;
  motivo: string | null;
  subtotal: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
  aplicado: NumericoDto;
  por_aplicar: NumericoDto;
  estado: string;
}

interface TotalesListadoDto {
  subtotal: NumericoDto;
  imponible: NumericoDto;
  imponible_0: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
  aplicado: NumericoDto;
  por_aplicar: NumericoDto;
}

interface ListaNcDto {
  data: FilaNcDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesListadoDto;
}

interface FilaAuditoriaDto {
  id: number;
  numero: string;
  estado: string;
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
  pages: number;
}

interface TotalesDto {
  subtotal: NumericoDto;
  imponible: NumericoDto;
  imponible_0: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
}

interface ItemDto {
  id: number | null;
  compra_item_id: number;
  producto_id: number | null;
  servicio_id: number | null;
  bodega_id: number | null;
  bodega_nombre: string | null;
  descripcion: string;
  cantidad: NumericoDto;
  precio_unitario: NumericoDto;
  descuento_porcentaje: NumericoDto;
  tipo_impuesto: string;
  subtotal: NumericoDto;
  iva_amount: NumericoDto;
  total: NumericoDto;
  movimiento_inventario_id: number | null;
  inventario_egresado_en: string | null;
}

interface CuotaDescontadaDto {
  cuota_id: number;
  numero_cuota: number;
  fecha_vencimiento: string | null;
  monto: NumericoDto;
}

interface MovimientoDto {
  id: number;
  codigo: string;
  tipo: string;
  bodega_id: number;
  bodega_nombre: string | null;
  descripcion: string;
  es_reverso: boolean;
  motivo: string | null;
  lineas: { producto: string; cantidad: NumericoDto }[];
}

interface ReasignacionDto {
  antes: Record<string, unknown>[];
  despues: Record<string, unknown>[];
  total_antes: NumericoDto;
  total_despues: NumericoDto;
  cambiado_por: string | null;
  cambiado_en: string;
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

interface BanderasDto {
  puede_editar: boolean;
  puede_procesar: boolean;
  puede_anular: boolean;
  puede_reasignar: boolean;
  puede_eliminar: boolean;
}

interface DetalleNcDto {
  id: number;
  numero: string;
  tipo: string;
  estado: string;
  compra: { id: number; numero: string | null; fecha: string | null };
  proveedor: { id: number; nombre: string; identificacion: string };
  fecha_emision: string;
  numero_autorizacion: string | null;
  clave_acceso: string | null;
  motivo_codigo: string | null;
  motivo: string | null;
  observacion: string | null;
  totales: TotalesDto;
  descuento: NumericoDto;
  items: ItemDto[];
  cuotas: CuotaDescontadaDto[];
  movimientos: MovimientoDto[];
  reasignaciones: ReasignacionDto[];
  anulacion: AnulacionDto | null;
  auditoria: AuditoriaDto;
  procesado: { en: string | null; por: string | null };
  aplicado_en: string | null;
  inventario_egresado_en: string | null;
  banderas: BanderasDto;
}

/* Contrato HTTP de compras (solo los campos que usa el formulario). */
interface CompraListaDto {
  data: Array<{
    id: number;
    numero_documento: string;
    proveedor_id: number;
    proveedor_nombre: string;
    proveedor_identificacion: string;
    fecha_emision: string;
    total: NumericoDto;
  }>;
}

interface CompraDetalleDto {
  id: number;
  numero_documento: string;
  estado: string;
  proveedor: { id: number; nombre: string; identificacion: string };
  items: Array<{
    id: number | null;
    codigo: string | null;
    descripcion: string;
    cantidad: NumericoDto;
    precio_unitario: NumericoDto;
    producto_id: number | null;
    servicio_id: number | null;
    bodega_id: number | null;
    bodega_nombre: string | null;
    cantidad_devuelta?: NumericoDto;
  }>;
  cuotas: Array<{
    id: number;
    numero_cuota: number;
    fecha_vencimiento: string;
    monto: NumericoDto;
    saldo: NumericoDto;
    estado: string;
  }>;
}

interface ListaProveedoresDto {
  data: Array<{
    id: number;
    nombres: string;
    razon_social: string | null;
    identificacion: string;
  }>;
}

interface ListaCatalogoDto<T> {
  data: T[];
}

function aNumero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(String(valor).replace("%", "").trim());
  return Number.isFinite(numero) ? numero : 0;
}

function aTotalesListado(dto: TotalesListadoDto): TotalesNc {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
    aplicado: aNumero(dto.aplicado),
    porAplicar: aNumero(dto.por_aplicar),
  };
}

function aFila(dto: FilaNcDto): FilaNc {
  return {
    id: dto.id,
    numero: dto.numero,
    compraId: dto.compra_id,
    compraNumero: dto.compra_numero,
    proveedorId: dto.proveedor_id,
    proveedorNombre: dto.proveedor_nombre,
    proveedorIdentificacion: dto.proveedor_identificacion,
    fechaEmision: dto.fecha_emision,
    numeroAutorizacion: dto.numero_autorizacion,
    tipo: dto.tipo as FilaNc["tipo"],
    motivo: dto.motivo,
    subtotal: aNumero(dto.subtotal),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
    aplicado: aNumero(dto.aplicado),
    porAplicar: aNumero(dto.por_aplicar),
    estado: dto.estado as FilaNc["estado"],
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaNc {
  return {
    id: dto.id,
    numero: dto.numero,
    estado: dto.estado as FilaAuditoriaNc["estado"],
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aItem(dto: ItemDto): ItemNc {
  return {
    id: dto.id,
    compraItemId: dto.compra_item_id,
    productoId: dto.producto_id,
    servicioId: dto.servicio_id,
    bodegaId: dto.bodega_id,
    bodegaNombre: dto.bodega_nombre,
    descripcion: dto.descripcion,
    cantidad: aNumero(dto.cantidad),
    precioUnitario: aNumero(dto.precio_unitario),
    descuentoPorcentaje: aNumero(dto.descuento_porcentaje),
    tipoImpuesto: dto.tipo_impuesto,
    subtotal: aNumero(dto.subtotal),
    ivaAmount: aNumero(dto.iva_amount),
    total: aNumero(dto.total),
    movimientoInventarioId: dto.movimiento_inventario_id,
    inventarioEgresadoEn: dto.inventario_egresado_en,
  };
}

function aCuotaDescontada(dto: CuotaDescontadaDto): CuotaDescontadaNc {
  return {
    cuotaId: dto.cuota_id,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
  };
}

function aMovimiento(dto: MovimientoDto): MovimientoNc {
  return {
    id: dto.id,
    codigo: dto.codigo,
    tipo: dto.tipo,
    bodegaId: dto.bodega_id,
    bodegaNombre: dto.bodega_nombre,
    descripcion: dto.descripcion,
    esReverso: dto.es_reverso,
    motivo: dto.motivo,
    lineas: dto.lineas.map((linea) => ({ producto: linea.producto, cantidad: aNumero(linea.cantidad) })),
  };
}

function aReasignacion(dto: ReasignacionDto): ReasignacionNc {
  return {
    antes: dto.antes,
    despues: dto.despues,
    totalAntes: aNumero(dto.total_antes),
    totalDespues: aNumero(dto.total_despues),
    cambiadoPor: dto.cambiado_por,
    cambiadoEn: dto.cambiado_en,
  };
}

function aAnulacion(dto: AnulacionDto | null): AnulacionNc | null {
  return dto ? { motivo: dto.motivo, usuario: dto.usuario, fecha: dto.fecha } : null;
}

function aBanderas(dto: BanderasDto): BanderasNc {
  return {
    puedeEditar: dto.puede_editar,
    puedeProcesar: dto.puede_procesar,
    puedeAnular: dto.puede_anular,
    puedeReasignar: dto.puede_reasignar,
    puedeEliminar: dto.puede_eliminar,
  };
}

function aTotalesDetalle(dto: TotalesDto): TotalesDetalleNc {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
  };
}

function aDetalle(dto: DetalleNcDto): DetalleNc {
  return {
    id: dto.id,
    numero: dto.numero,
    tipo: dto.tipo as DetalleNc["tipo"],
    estado: dto.estado as DetalleNc["estado"],
    compra: dto.compra,
    proveedor: dto.proveedor,
    fechaEmision: dto.fecha_emision,
    numeroAutorizacion: dto.numero_autorizacion,
    claveAcceso: dto.clave_acceso,
    motivoCodigo: dto.motivo_codigo,
    motivo: dto.motivo,
    observacion: dto.observacion,
    totales: aTotalesDetalle(dto.totales),
    descuento: aNumero(dto.descuento),
    items: dto.items.map(aItem),
    cuotas: dto.cuotas.map(aCuotaDescontada),
    movimientos: dto.movimientos.map(aMovimiento),
    reasignaciones: dto.reasignaciones.map(aReasignacion),
    anulacion: aAnulacion(dto.anulacion),
    auditoria: {
      creadoPor: dto.auditoria.creado_por,
      creadoEn: dto.auditoria.creado_en,
      actualizadoPor: dto.auditoria.actualizado_por,
      actualizadoEn: dto.auditoria.actualizado_en,
      eliminadoPor: dto.auditoria.eliminado_por,
      eliminadoEn: dto.auditoria.eliminado_en,
    } satisfies AuditoriaNc,
    procesado: dto.procesado,
    aplicadoEn: dto.aplicado_en,
    inventarioEgresadoEn: dto.inventario_egresado_en,
    banderas: aBanderas(dto.banderas),
  };
}

function aCompraItem(dto: CompraDetalleDto["items"][number]): ItemCompraNc {
  return {
    id: dto.id ?? 0,
    codigo: dto.codigo,
    descripcion: dto.descripcion,
    cantidad: aNumero(dto.cantidad),
    precioUnitario: aNumero(dto.precio_unitario),
    productoId: dto.producto_id,
    servicioId: dto.servicio_id,
    bodegaId: dto.bodega_id,
    bodegaNombre: dto.bodega_nombre,
    cantidadDevuelta: dto.cantidad_devuelta === undefined || dto.cantidad_devuelta === null ? undefined : aNumero(dto.cantidad_devuelta),
  };
}

function aCompraCuota(dto: CompraDetalleDto["cuotas"][number]): CuotaCompraNc {
  return {
    id: dto.id,
    numeroCuota: dto.numero_cuota,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
    saldo: aNumero(dto.saldo),
    estado: dto.estado,
  };
}

function parametrosListado(consulta: ConsultaNc): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    estado: consulta.estado,
    tipo: consulta.tipo,
    proveedor_id: consulta.proveedorId,
    emision_desde: consulta.emisionDesde,
    emision_hasta: consulta.emisionHasta,
  };
}

/** Cuerpo de crear o editar (snake_case). Solo se envían las líneas con cantidad. */
function aBodyNc(input: NotaCreditoInput): Record<string, unknown> {
  return {
    numero: input.numero,
    compra_id: input.compraId,
    fecha_emision: input.fechaEmision,
    tipo: input.tipo,
    motivo_codigo: input.motivoCodigo || null,
    motivo: input.motivo || null,
    observacion: input.observacion || null,
    numero_autorizacion: input.numeroAutorizacion || null,
    clave_acceso: input.claveAcceso || null,
    items: input.lineas
      .filter((linea) => linea.cantidad !== "")
      .map((linea) => ({
        compra_item_id: linea.compraItemId,
        cantidad: linea.cantidad,
        bodega_id: linea.bodegaId,
      })),
  };
}

async function listarNc(consulta: ConsultaNc): Promise<ListadoNc> {
  const dto = await httpClient<ListaNcDto>(`${RUTA}/`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotalesListado(dto.totales),
  };
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaNc> {
  const dto = await httpClient<ListaAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return { items: dto.data.map(aFilaAuditoria), total: dto.total, page: dto.page, size: dto.size };
}

async function obtenerNc(id: number): Promise<DetalleNc> {
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/${id}`));
}

async function crearNc(input: NotaCreditoInput): Promise<DetalleNc> {
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/`, { method: "POST", body: aBodyNc(input) }));
}

async function actualizarNc(id: number, input: NotaCreditoInput): Promise<DetalleNc> {
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/${id}`, { method: "PUT", body: aBodyNc(input) }));
}

async function eliminarNc(id: number): Promise<void> {
  await httpClient<void>(`${RUTA}/${id}`, { method: "DELETE" });
}

/** Procesa el borrador: aplica la nota a las cuotas y, si es devolución, egresa la mercadería. */
async function procesarNc(id: number): Promise<DetalleNc> {
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/${id}/procesar`, { method: "POST" }));
}

/** Reasigna las cuotas descontadas. La suma debe ser igual al total de la nota. */
async function reasignarNc(id: number, asignaciones: AsignacionNc[]): Promise<DetalleNc> {
  const body = {
    asignaciones: asignaciones.map((asignacion) => ({ cuota_id: asignacion.cuotaId, monto: asignacion.monto })),
  };
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/${id}/reasignar`, { method: "POST", body }));
}

async function anularNc(id: number, motivo: string): Promise<DetalleNc> {
  return aDetalle(await httpClient<DetalleNcDto>(`${RUTA}/${id}/anular`, { method: "POST", body: { motivo } }));
}

/** PDF de la nota de crédito (descarga). */
async function descargarPdf(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/pdf`);
}

/** Compras PROCESADAS para el selector (búsqueda remota por número o proveedor). */
async function buscarComprasProcesadas(search: string): Promise<CompraOpcionNc[]> {
  const dto = await httpClient<CompraListaDto>("/compras/", {
    params: { search, estado: "PROCESADA", page: 1, size: TAMANIO_LISTA_COMPRAS },
  });
  return dto.data.map((compra) => ({
    id: compra.id,
    numero: compra.numero_documento,
    fecha: compra.fecha_emision,
    proveedorId: compra.proveedor_id,
    proveedorNombre: compra.proveedor_nombre,
    proveedorIdentificacion: compra.proveedor_identificacion,
    total: aNumero(compra.total),
  }));
}

/** Proveedores para el selector (búsqueda remota). Nombre: razón social o nombres. */
async function buscarProveedores(search: string): Promise<ProveedorOpcionNc[]> {
  const dto = await httpClient<ListaProveedoresDto>("/proveedores/", {
    params: { search, page: 1, size: TAMANIO_LISTA_COMPRAS },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
  }));
}

/** Detalle de la compra con sus líneas y cuotas (para acreditar y reasignar). */
async function obtenerCompra(id: number): Promise<CompraDetalleNc> {
  const dto = await httpClient<CompraDetalleDto>(`/compras/${id}`);
  return {
    id: dto.id,
    numero: dto.numero_documento,
    estado: dto.estado,
    proveedorId: dto.proveedor.id,
    proveedorNombre: dto.proveedor.nombre,
    proveedorIdentificacion: dto.proveedor.identificacion,
    items: dto.items.filter((item) => item.id !== null).map(aCompraItem),
    cuotas: dto.cuotas.map(aCompraCuota),
  };
}

async function listarBodegas(): Promise<{ id: number; nombre: string }[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string }>>("/bodegas/", {
    params: { activo: true, size: TAMANIO_LISTA_CATALOGO },
  });
  return dto.data.map((item) => ({ id: item.id, nombre: item.nombre }));
}

export const notasCreditoProveedorApi = {
  listarNc,
  listarAuditoria,
  obtenerNc,
  crearNc,
  actualizarNc,
  eliminarNc,
  procesarNc,
  reasignarNc,
  anularNc,
  descargarPdf,
  buscarComprasProcesadas,
  buscarProveedores,
  obtenerCompra,
  listarBodegas,
};
