import { httpClient, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AccionEvento,
  CategoriaOpcion,
  ComprobanteDetalle,
  ComprobanteItem,
  ComprobanteListItem,
  ComprobantesQuery,
  EmisorNoRegistrado,
  EstadoComprobante,
  EstadoCarga,
  EstadoJob,
  EstadoLineaJob,
  EventoComprobante,
  EventosQuery,
  FilaLoteHomologacion,
  FilaRegistroProveedor,
  HomologacionInput,
  JobImportacion,
  LineaJob,
  Pagina,
  ProductoNuevoInput,
  ProductoOpcion,
  ResultadoCarga,
  ResultadoEnvioCompra,
  ResultadoFila,
  ServicioOpcion,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/api/v1/comprobantes-recibidos). Viven solo en infraestructura. */

type NumericoDto = number | string | null | undefined;

interface ListaApiDto<T> {
  data: T[];
}

interface ListaComprobantesDto {
  items: ComprobanteListDto[];
  total: number;
  page: number;
  size: number;
}

interface ComprobanteListDto {
  id: number;
  numero_documento: string;
  tipo_compra: string | null;
  fecha_emision: string;
  ruc_emisor: string;
  razon_social_emisor: string | null;
  proveedor_id: number | null;
  es_proveedor: boolean;
  identificacion_receptor: string | null;
  numero_autorizacion: string;
  importe_total: NumericoDto;
  homologados: number;
  total_items: number;
  estado: EstadoComprobante;
  compra_id: number | null;
  tiene_xml: boolean;
}

interface ItemDto {
  id: number;
  numero_linea: number | null;
  codigo_principal: string | null;
  codigo_auxiliar: string | null;
  descripcion: string;
  cantidad: NumericoDto;
  precio_unitario: NumericoDto;
  descuento: NumericoDto;
  precio_sin_impuesto: NumericoDto;
  tarifa_iva: NumericoDto;
  impuesto: NumericoDto;
  codigo_impuesto: string | null;
  codigo_porcentaje: string | null;
  detalles_adicionales: { nombre: string; valor: string }[] | null;
  homologado: boolean;
  producto_id: number | null;
  producto_nombre: string | null;
  producto_codigo: string | null;
  servicio_id: number | null;
  servicio_nombre: string | null;
  servicio_codigo: string | null;
}

interface DetalleDto extends ComprobanteListDto {
  direccion_establecimiento: string | null;
  valor_sin_impuestos: NumericoDto;
  impuestos: NumericoDto;
  creado_por_nombre: string | null;
  items: ItemDto[];
}

interface LineaJobDto {
  id: number;
  clave_acceso: string;
  estado: EstadoLineaJob;
  motivo: string | null;
  tipo_comprobante: string | null;
}

interface JobDto {
  id: number;
  nombre_archivo: string;
  estado: EstadoJob;
  total: number;
  procesados: number;
  cargados: number;
  omitidos: number;
  errores: number;
  creado_en: string;
  finalizado_en: string | null;
  lineas_error: LineaJobDto[];
}

interface ResultadoCargaDto {
  referencia: string;
  estado: EstadoCarga;
  motivo: string | null;
  id: number | null;
}

interface EmisorDto {
  identificacion: string;
  tipo_identificacion: EmisorNoRegistrado["tipoIdentificacion"];
  razon_social: string;
  direccion: string | null;
  cantidad_comprobantes: number;
}

interface ResultadoFilaDto {
  clave: string;
  ok: boolean;
  motivo: string | null;
}

interface ResultadoEnvioDto {
  id: number;
  ok: boolean;
  motivo: string | null;
}

interface EventoDto {
  id: number;
  comprobante_id: number | null;
  numero_autorizacion: string | null;
  accion: AccionEvento;
  usuario_nombre: string | null;
  creado_en: string;
  valores_anteriores: unknown;
  valores_nuevos: unknown;
}

interface ProductoDto {
  id: number;
  codigo: string;
  nombre: string;
}

interface ServicioDto {
  id: number;
  codigo: string;
  nombre: string;
}

interface CategoriaDto {
  id: number;
  nombre: string;
}

function numero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const parseado = typeof valor === "number" ? valor : Number(valor);
  return Number.isFinite(parseado) ? parseado : 0;
}

function aListItem(dto: ComprobanteListDto): ComprobanteListItem {
  return {
    id: dto.id,
    numeroDocumento: dto.numero_documento,
    tipoCompra: dto.tipo_compra,
    fechaEmision: dto.fecha_emision,
    rucEmisor: dto.ruc_emisor,
    razonSocialEmisor: dto.razon_social_emisor ?? "",
    proveedorId: dto.proveedor_id,
    esProveedor: dto.es_proveedor,
    identificacionReceptor: dto.identificacion_receptor ?? "",
    numeroAutorizacion: dto.numero_autorizacion,
    importeTotal: numero(dto.importe_total),
    homologados: dto.homologados,
    totalItems: dto.total_items,
    estado: dto.estado,
    compraId: dto.compra_id,
    tieneXml: dto.tiene_xml,
  };
}

function aItem(dto: ItemDto): ComprobanteItem {
  return {
    id: dto.id,
    numeroLinea: dto.numero_linea,
    codigoPrincipal: dto.codigo_principal,
    codigoAuxiliar: dto.codigo_auxiliar,
    descripcion: dto.descripcion,
    cantidad: numero(dto.cantidad),
    precioUnitario: numero(dto.precio_unitario),
    descuento: numero(dto.descuento),
    precioSinImpuesto: numero(dto.precio_sin_impuesto),
    tarifaIva: numero(dto.tarifa_iva),
    impuesto: numero(dto.impuesto),
    codigoImpuesto: dto.codigo_impuesto,
    codigoPorcentaje: dto.codigo_porcentaje,
    detallesAdicionales: dto.detalles_adicionales ?? [],
    homologado: dto.homologado,
    productoId: dto.producto_id,
    productoNombre: dto.producto_nombre,
    productoCodigo: dto.producto_codigo,
    servicioId: dto.servicio_id,
    servicioNombre: dto.servicio_nombre,
    servicioCodigo: dto.servicio_codigo,
  };
}

function aDetalle(dto: DetalleDto): ComprobanteDetalle {
  return {
    ...aListItem(dto),
    direccionEstablecimiento: dto.direccion_establecimiento,
    valorSinImpuestos: numero(dto.valor_sin_impuestos),
    impuestos: numero(dto.impuestos),
    creadoPorNombre: dto.creado_por_nombre,
    items: dto.items.map(aItem),
  };
}

function aLineaJob(dto: LineaJobDto): LineaJob {
  return {
    id: dto.id,
    claveAcceso: dto.clave_acceso,
    estado: dto.estado,
    motivo: dto.motivo,
    tipoComprobante: dto.tipo_comprobante,
  };
}

function aJob(dto: JobDto): JobImportacion {
  return {
    id: dto.id,
    nombreArchivo: dto.nombre_archivo,
    estado: dto.estado,
    total: dto.total,
    procesados: dto.procesados,
    cargados: dto.cargados,
    omitidos: dto.omitidos,
    errores: dto.errores,
    creadoEn: dto.creado_en,
    finalizadoEn: dto.finalizado_en,
    lineasError: (dto.lineas_error ?? []).map(aLineaJob),
  };
}

function aResultadoCarga(dto: ResultadoCargaDto): ResultadoCarga {
  return { referencia: dto.referencia, estado: dto.estado, motivo: dto.motivo, id: dto.id };
}

function aEmisor(dto: EmisorDto): EmisorNoRegistrado {
  return {
    identificacion: dto.identificacion,
    tipoIdentificacion: dto.tipo_identificacion,
    razonSocial: dto.razon_social ?? "",
    direccion: dto.direccion,
    cantidadComprobantes: dto.cantidad_comprobantes,
  };
}

function aEvento(dto: EventoDto): EventoComprobante {
  return {
    id: dto.id,
    comprobanteId: dto.comprobante_id,
    numeroAutorizacion: dto.numero_autorizacion,
    accion: dto.accion,
    usuarioNombre: dto.usuario_nombre,
    creadoEn: dto.creado_en,
    valoresAnteriores: dto.valores_anteriores,
    valoresNuevos: dto.valores_nuevos,
  };
}

function cuerpoProducto(producto: ProductoNuevoInput): Record<string, unknown> {
  return {
    codigo: producto.codigo,
    nombre: producto.nombre,
    descripcion: producto.descripcion,
    codigo_barras: producto.codigoBarras,
    categoria_id: producto.categoriaId,
    unidad_medida: producto.unidadMedida,
    precio_venta: producto.precioVenta,
    tipo_impuesto: producto.tipoImpuesto,
    aplica_iva: producto.aplicaIva,
    activo: producto.activo,
  };
}

/** Cuerpo de la homologación (mismo formato en la individual y en cada fila del lote). */
function cuerpoHomologacion(homologacion: HomologacionInput): Record<string, unknown> {
  if (homologacion.modo === "producto_nuevo") {
    return { modo: homologacion.modo, producto: cuerpoProducto(homologacion.producto) };
  }
  if (homologacion.modo === "producto_existente") {
    return { modo: homologacion.modo, producto_id: homologacion.productoId };
  }
  return { modo: homologacion.modo, servicio_id: homologacion.servicioId };
}

const BASE = "/comprobantes-recibidos";

function parametrosListado(query: ComprobantesQuery): QueryParams {
  return {
    page: query.page,
    size: query.size,
    fecha_desde: query.fechaDesde,
    fecha_hasta: query.fechaHasta,
    estado: query.estado,
    q: query.q,
  };
}

async function listar(query: ComprobantesQuery): Promise<Pagina<ComprobanteListItem>> {
  const dto = await httpClient<ListaComprobantesDto>(`${BASE}/`, { params: parametrosListado(query) });
  return { items: dto.items.map(aListItem), total: dto.total, page: dto.page, size: dto.size };
}

async function obtener(id: number): Promise<ComprobanteDetalle> {
  return aDetalle(await httpClient<DetalleDto>(`${BASE}/${id}`));
}

/** Carga del TXT: crea el job en segundo plano (202). Devuelve su id. */
async function importarTxt(archivo: File): Promise<number> {
  const form = new FormData();
  form.append("file", archivo);
  const dto = await httpClient<{ id: number }>(`${BASE}/importar/txt`, { method: "POST", body: form });
  return dto.id;
}

/** Carga de uno o varios XML. Resultado por archivo (la respuesta sigue siendo 201). */
async function importarXml(archivos: File[]): Promise<ResultadoCarga[]> {
  const form = new FormData();
  for (const archivo of archivos) {
    form.append("files", archivo);
  }
  const dto = await httpClient<{ resultados: ResultadoCargaDto[] }>(`${BASE}/importar/xml`, {
    method: "POST",
    body: form,
  });
  return dto.resultados.map(aResultadoCarga);
}

/** Carga por claves de acceso. Resultado por clave. */
async function importarClaves(clavesAcceso: string[]): Promise<ResultadoCarga[]> {
  const dto = await httpClient<{ resultados: ResultadoCargaDto[] }>(`${BASE}/importar/clave-acceso`, {
    method: "POST",
    body: { claves_acceso: clavesAcceso },
  });
  return dto.resultados.map(aResultadoCarga);
}

async function listarJobs(): Promise<JobImportacion[]> {
  const dto = await httpClient<JobDto[]>(`${BASE}/jobs-importacion`);
  return dto.map(aJob);
}

async function obtenerJob(jobId: number): Promise<JobImportacion> {
  return aJob(await httpClient<JobDto>(`${BASE}/jobs-importacion/${jobId}`));
}

async function reintentarFallidos(jobId: number): Promise<void> {
  await httpClient<{ id: number }>(`${BASE}/jobs-importacion/${jobId}/reintentar-fallidos`, { method: "POST" });
}

async function eliminar(id: number): Promise<void> {
  await httpClient<void>(`${BASE}/${id}`, { method: "DELETE" });
}

async function reconsultarXml(id: number): Promise<ComprobanteDetalle> {
  return aDetalle(await httpClient<DetalleDto>(`${BASE}/${id}/reconsultar-xml`, { method: "POST" }));
}

async function homologarItem(comprobanteId: number, itemId: number, homologacion: HomologacionInput): Promise<ComprobanteDetalle> {
  return aDetalle(
    await httpClient<DetalleDto>(`${BASE}/${comprobanteId}/items/${itemId}/homologacion`, {
      method: "PUT",
      body: cuerpoHomologacion(homologacion),
    }),
  );
}

async function deshacerHomologacion(comprobanteId: number, itemId: number): Promise<void> {
  await httpClient<void>(`${BASE}/${comprobanteId}/items/${itemId}/homologacion`, { method: "DELETE" });
}

/** Homologación masiva todo o nada: si una fila es inválida el backend no guarda ninguna. */
async function homologarLote(filas: FilaLoteHomologacion[]): Promise<number> {
  const dto = await httpClient<{ actualizados: number }>(`${BASE}/homologaciones/lote`, {
    method: "POST",
    body: {
      items: filas.map((fila) => ({
        comprobante_id: fila.comprobanteId,
        item_id: fila.itemId,
        ...cuerpoHomologacion(fila.homologacion),
      })),
    },
  });
  return dto.actualizados;
}

async function listarEmisoresNoRegistrados(): Promise<EmisorNoRegistrado[]> {
  const dto = await httpClient<EmisorDto[]>(`${BASE}/proveedores-no-registrados`);
  return dto.map(aEmisor);
}

/** Registro de proveedores en lote: resultado por fila (cada fila en su transacción). */
async function registrarProveedoresLote(filas: FilaRegistroProveedor[]): Promise<ResultadoFila[]> {
  const dto = await httpClient<{ resultados: ResultadoFilaDto[] }>(`${BASE}/proveedores/registro-lote`, {
    method: "POST",
    body: {
      proveedores: filas.map((fila) => ({
        identificacion: fila.identificacion,
        tipo_persona: fila.tipoPersona,
        nombres: fila.nombres,
        razon_social: fila.razonSocial,
        direccion: fila.direccion,
        telefono: null,
        correo: null,
        grupo_proveedor_id: fila.grupoProveedorId,
        activo: fila.activo,
      })),
    },
  });
  return dto.resultados.map((row) => ({ clave: row.clave, ok: row.ok, motivo: row.motivo }));
}

/** Envío a Compras: un borrador por comprobante, resultado por comprobante. */
async function enviarCompras(ids: number[]): Promise<ResultadoEnvioCompra[]> {
  const dto = await httpClient<{ resultados: ResultadoEnvioDto[] }>(`${BASE}/enviar-compras`, {
    method: "POST",
    body: { comprobante_ids: ids },
  });
  return dto.resultados.map((row) => ({ id: row.id, ok: row.ok, motivo: row.motivo }));
}

async function listarEventos(query: EventosQuery): Promise<Pagina<EventoComprobante>> {
  const dto = await httpClient<{ items: EventoDto[]; total: number; page: number; size: number }>(`${BASE}/eventos`, {
    params: { page: query.page, size: query.size, fecha_desde: query.fechaDesde, fecha_hasta: query.fechaHasta },
  });
  return { items: dto.items.map(aEvento), total: dto.total, page: dto.page, size: dto.size };
}

/* Catálogos para homologar: categorías, productos y servicios (búsqueda remota). */

async function listarCategorias(): Promise<CategoriaOpcion[]> {
  const dto = await httpClient<ListaApiDto<CategoriaDto>>("/categorias-producto/", {
    params: { activo: true, size: 200 },
  });
  return dto.data.map((row) => ({ id: row.id, nombre: row.nombre }));
}

async function buscarProductos(texto: string): Promise<ProductoOpcion[]> {
  const dto = await httpClient<ListaApiDto<ProductoDto>>("/productos/", {
    params: { search: texto, page: 1, size: 20, activo: true },
  });
  return dto.data.map((row) => ({ id: row.id, codigo: row.codigo, nombre: row.nombre }));
}

async function buscarServicios(texto: string): Promise<ServicioOpcion[]> {
  const dto = await httpClient<ListaApiDto<ServicioDto>>("/servicios/", {
    params: { search: texto, page: 1, size: 20, activo: true },
  });
  return dto.data.map((row) => ({ id: row.id, codigo: row.codigo, nombre: row.nombre }));
}

export const comprobantesApi = {
  listar,
  obtener,
  importarTxt,
  importarXml,
  importarClaves,
  listarJobs,
  obtenerJob,
  reintentarFallidos,
  eliminar,
  reconsultarXml,
  homologarItem,
  deshacerHomologacion,
  homologarLote,
  listarEmisoresNoRegistrados,
  registrarProveedoresLote,
  enviarCompras,
  listarEventos,
  listarCategorias,
  buscarProductos,
  buscarServicios,
};
