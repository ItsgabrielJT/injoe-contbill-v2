import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AnulacionNota,
  AuditoriaNota,
  BanderasNota,
  ConsultaNotas,
  CuotaNota,
  CuotaPrevistaNota,
  DetallesNotaInput,
  DetalleNota,
  FilaAuditoriaNota,
  FilaNota,
  ItemCatalogoNota,
  ItemNota,
  ItemNotaInput,
  LineaIngresoNota,
  ListadoAuditoriaNotas,
  ListadoNotas,
  MovimientoNota,
  NotaInput,
  OpcionCatalogoNota,
  ProcesarNotaInput,
  ProveedorOpcionNota,
  TotalesDetalleNota,
  TotalesNotas,
  VistaPreviaNota,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/notas-venta-compra y catálogos). Viven solo en infraestructura. */

type NumericoDto = number | string | null | undefined;

const RUTA = "/notas-venta-compra";
const TAMANIO_LISTA_CATALOGO = 200;
const TAMANIO_LISTA_PROVEEDORES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const NOTAS_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface FilaNotaDto {
  id: number;
  numero_nota: string;
  proveedor_id: number;
  proveedor_nombre: string;
  proveedor_identificacion: string;
  fecha_emision: string;
  fecha_vencimiento: string | null;
  numero_autorizacion: string | null;
  subtotal: NumericoDto;
  descuento: NumericoDto;
  total: NumericoDto;
  pagado: NumericoDto;
  saldo: NumericoDto;
  estado: string;
  stock: string;
}

interface TotalesListadoDto {
  subtotal: NumericoDto;
  imponible: NumericoDto;
  imponible_0: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
  pagado: NumericoDto;
  saldo: NumericoDto;
  descuento?: NumericoDto;
}

interface ListaNotasDto {
  data: FilaNotaDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesListadoDto;
}

interface FilaAuditoriaDto {
  id: number;
  numero_nota: string;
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
  producto_id: number | null;
  servicio_id: number | null;
  bodega_id: number | null;
  bodega_nombre: string | null;
  codigo: string | null;
  descripcion: string;
  cantidad: NumericoDto;
  precio_unitario: NumericoDto;
  descuento_porcentaje: NumericoDto;
  tipo_impuesto: string;
  subtotal: NumericoDto;
  iva_amount: NumericoDto;
  total: NumericoDto;
  movimiento_inventario_id: number | null;
  inventario_ingresado_en: string | null;
}

interface CuotaDto {
  id: number;
  numero_cuota: number;
  fecha_emision: string;
  fecha_vencimiento: string;
  monto: NumericoDto;
  pagado: NumericoDto;
  saldo: NumericoDto;
  estado: string;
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
  puede_ingresar_stock: boolean;
  puede_anular: boolean;
  puede_eliminar: boolean;
}

interface DetalleNotaDto {
  id: number;
  numero_nota: string;
  estado: string;
  proveedor: { id: number; nombre: string; identificacion: string };
  fecha_emision: string;
  fecha_vencimiento: string | null;
  fecha_pago: string | null;
  fecha_autorizacion_sri: string | null;
  numero_autorizacion: string | null;
  tipo_credito: { id: number; nombre: string } | null;
  bodega: { id: number; nombre: string } | null;
  forma_pago: { id: number; nombre: string } | null;
  notas: string | null;
  porcentaje: NumericoDto;
  totales: TotalesDto;
  descuento: NumericoDto;
  items: ItemDto[];
  cuotas: CuotaDto[];
  movimientos: MovimientoDto[];
  pagos_aplicados: Record<string, unknown>[];
  anulacion: AnulacionDto | null;
  auditoria: AuditoriaDto;
  procesado: { en: string | null; por: string | null };
  inventario_ingresado_en: string | null;
  banderas: BanderasDto;
}

interface VistaPreviaDto {
  lineas: ItemDto[];
  totales: TotalesDto;
  cronograma: { numero_cuota: number; fecha_vencimiento: string; monto: NumericoDto; saldo: NumericoDto }[];
}

interface ItemCatalogoDto {
  tipo: "PRODUCTO" | "SERVICIO";
  id: number;
  codigo: string | null;
  nombre: string;
  tipo_impuesto: string;
  aplica_inventario: boolean;
  precio_compra: NumericoDto;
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

function aTotalesListado(dto: TotalesListadoDto): TotalesNotas {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    saldo: aNumero(dto.saldo),
    descuento: dto.descuento === undefined || dto.descuento === null ? undefined : aNumero(dto.descuento),
  };
}

function aFila(dto: FilaNotaDto): FilaNota {
  return {
    id: dto.id,
    numeroNota: dto.numero_nota,
    proveedorId: dto.proveedor_id,
    proveedorNombre: dto.proveedor_nombre,
    proveedorIdentificacion: dto.proveedor_identificacion,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    numeroAutorizacion: dto.numero_autorizacion,
    subtotal: aNumero(dto.subtotal),
    descuento: aNumero(dto.descuento),
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    saldo: aNumero(dto.saldo),
    estado: dto.estado as FilaNota["estado"],
    stock: dto.stock,
  };
}

function aAuditoria(dto: AuditoriaDto): AuditoriaNota {
  return {
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaNota {
  return {
    id: dto.id,
    numeroNota: dto.numero_nota,
    estado: dto.estado as FilaAuditoriaNota["estado"],
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aItem(dto: ItemDto): ItemNota {
  return {
    id: dto.id,
    productoId: dto.producto_id,
    servicioId: dto.servicio_id,
    bodegaId: dto.bodega_id,
    bodegaNombre: dto.bodega_nombre,
    codigo: dto.codigo,
    descripcion: dto.descripcion,
    cantidad: aNumero(dto.cantidad),
    precioUnitario: aNumero(dto.precio_unitario),
    descuentoPorcentaje: aNumero(dto.descuento_porcentaje),
    tipoImpuesto: dto.tipo_impuesto as ItemNota["tipoImpuesto"],
    subtotal: aNumero(dto.subtotal),
    ivaAmount: aNumero(dto.iva_amount),
    total: aNumero(dto.total),
    movimientoInventarioId: dto.movimiento_inventario_id,
    inventarioIngresadoEn: dto.inventario_ingresado_en,
  };
}

function aCuota(dto: CuotaDto): CuotaNota {
  return {
    id: dto.id,
    numeroCuota: dto.numero_cuota,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
    pagado: aNumero(dto.pagado),
    saldo: aNumero(dto.saldo),
    estado: dto.estado,
  };
}

function aMovimiento(dto: MovimientoDto): MovimientoNota {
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

function aAnulacion(dto: AnulacionDto | null): AnulacionNota | null {
  return dto ? { motivo: dto.motivo, usuario: dto.usuario, fecha: dto.fecha } : null;
}

function aBanderas(dto: BanderasDto): BanderasNota {
  return {
    puedeEditar: dto.puede_editar,
    puedeProcesar: dto.puede_procesar,
    puedeIngresarStock: dto.puede_ingresar_stock,
    puedeAnular: dto.puede_anular,
    puedeEliminar: dto.puede_eliminar,
  };
}

function aTotalesDetalle(dto: TotalesDto): TotalesDetalleNota {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
  };
}

function aDetalle(dto: DetalleNotaDto): DetalleNota {
  return {
    id: dto.id,
    numeroNota: dto.numero_nota,
    estado: dto.estado as DetalleNota["estado"],
    proveedor: { id: dto.proveedor.id, nombre: dto.proveedor.nombre, identificacion: dto.proveedor.identificacion },
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    fechaPago: dto.fecha_pago,
    fechaAutorizacionSri: dto.fecha_autorizacion_sri,
    numeroAutorizacion: dto.numero_autorizacion,
    tipoCredito: dto.tipo_credito,
    bodega: dto.bodega,
    formaPago: dto.forma_pago,
    notas: dto.notas,
    porcentaje: aNumero(dto.porcentaje),
    totales: aTotalesDetalle(dto.totales),
    descuento: aNumero(dto.descuento),
    items: dto.items.map(aItem),
    cuotas: dto.cuotas.map(aCuota),
    movimientos: dto.movimientos.map(aMovimiento),
    pagosAplicados: dto.pagos_aplicados,
    anulacion: aAnulacion(dto.anulacion),
    auditoria: aAuditoria(dto.auditoria),
    procesado: dto.procesado,
    inventarioIngresadoEn: dto.inventario_ingresado_en,
    banderas: aBanderas(dto.banderas),
  };
}

function aVistaPrevia(dto: VistaPreviaDto): VistaPreviaNota {
  return {
    totales: aTotalesDetalle(dto.totales),
    lineas: dto.lineas.map(aItem),
    cronograma: dto.cronograma.map(
      (cuota): CuotaPrevistaNota => ({
        numeroCuota: cuota.numero_cuota,
        fechaVencimiento: cuota.fecha_vencimiento,
        monto: aNumero(cuota.monto),
        saldo: aNumero(cuota.saldo),
      }),
    ),
  };
}

function aItemCatalogo(dto: ItemCatalogoDto): ItemCatalogoNota {
  return {
    tipo: dto.tipo,
    id: dto.id,
    codigo: dto.codigo,
    nombre: dto.nombre,
    tipoImpuesto: dto.tipo_impuesto,
    aplicaInventario: dto.aplica_inventario,
    precioCompra: dto.precio_compra === null || dto.precio_compra === undefined ? null : aNumero(dto.precio_compra),
  };
}

/** Parámetros de consulta con los nombres que espera el backend. */
function parametrosListado(consulta: ConsultaNotas): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    estado: consulta.estado,
    proveedor_id: consulta.proveedorId,
    emision_desde: consulta.emisionDesde,
    emision_hasta: consulta.emisionHasta,
  };
}

function aBodyItem(item: ItemNotaInput): Record<string, unknown> {
  return {
    producto_id: item.productoId,
    servicio_id: item.servicioId,
    bodega_id: item.bodegaId,
    codigo: item.codigo || null,
    descripcion: item.descripcion || null,
    cantidad: item.cantidad,
    precio_unitario: item.precioUnitario,
    descuento_porcentaje: item.descuentoPorcentaje || "0",
    tipo_impuesto: item.tipoImpuesto,
  };
}

/** Cuerpo de crear, editar o vista previa (snake_case). El backend recalcula los totales. */
function aBodyNota(input: NotaInput): Record<string, unknown> {
  return {
    numero_nota: input.numeroNota,
    proveedor_id: input.proveedorId,
    fecha_emision: input.fechaEmision,
    fecha_vencimiento: input.fechaVencimiento || null,
    fecha_pago: input.fechaPago || null,
    tipo_credito_id: input.tipoCreditoId,
    bodega_id: input.bodegaId,
    forma_pago_id: input.formaPagoId,
    numero_autorizacion: input.numeroAutorizacion || null,
    notas: input.notas || null,
    items: input.items.map(aBodyItem),
  };
}

async function listarNotas(consulta: ConsultaNotas): Promise<ListadoNotas> {
  const dto = await httpClient<ListaNotasDto>(`${RUTA}/`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotalesListado(dto.totales),
  };
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaNotas> {
  const dto = await httpClient<ListaAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return { items: dto.data.map(aFilaAuditoria), total: dto.total, page: dto.page, size: dto.size };
}

async function obtenerNota(id: number): Promise<DetalleNota> {
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/${id}`));
}

async function vistaPrevia(input: NotaInput): Promise<VistaPreviaNota> {
  const dto = await httpClient<VistaPreviaDto>(`${RUTA}/vista-previa`, { method: "POST", body: aBodyNota(input) });
  return aVistaPrevia(dto);
}

async function crearNota(input: NotaInput): Promise<DetalleNota> {
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/`, { method: "POST", body: aBodyNota(input) }));
}

async function actualizarNota(id: number, input: NotaInput): Promise<DetalleNota> {
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/${id}`, { method: "PUT", body: aBodyNota(input) }));
}

async function eliminarNota(id: number): Promise<void> {
  await httpClient<void>(`${RUTA}/${id}`, { method: "DELETE" });
}

/** Procesa el borrador: autorización SRI, su fecha y, opcionales, vencimiento y fecha de pago. Crea cuotas CxP. */
/** PATCH de detalles de una nota procesada (notas, autorización y su fecha). */
async function actualizarDetalles(id: number, datos: DetallesNotaInput): Promise<DetalleNota> {
  const body = {
    notas: datos.notas,
    numero_autorizacion: datos.numeroAutorizacion,
    fecha_autorizacion_sri: datos.fechaAutorizacionSri ? `${datos.fechaAutorizacionSri}T00:00:00` : undefined,
  };
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/${id}/detalles`, { method: "PATCH", body }));
}

async function procesarNota(id: number, datos: ProcesarNotaInput): Promise<DetalleNota> {
  return aDetalle(
    await httpClient<DetalleNotaDto>(`${RUTA}/${id}/procesar`, {
      method: "POST",
      body: {
        numero_autorizacion: datos.numeroAutorizacion,
        fecha_autorizacion_sri: `${datos.fechaAutorizacionSri}T00:00:00`,
        fecha_vencimiento: datos.fechaVencimiento || null,
        fecha_pago: datos.fechaPago || null,
      },
    }),
  );
}

async function ingresarStock(id: number, lineas: LineaIngresoNota[]): Promise<DetalleNota> {
  const body = { lineas: lineas.map((linea) => ({ item_id: linea.itemId, bodega_id: linea.bodegaId })) };
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/${id}/ingresar-stock`, { method: "POST", body }));
}

async function anularNota(id: number, motivo: string): Promise<DetalleNota> {
  return aDetalle(await httpClient<DetalleNotaDto>(`${RUTA}/${id}/anular`, { method: "POST", body: { motivo } }));
}

/** PDF de la nota (descarga). */
async function descargarPdf(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/pdf`);
}

/** Ítems (productos y servicios) para el selector. Con proveedor, trae su precio de compra. */
async function buscarItems(search: string, proveedorId: number | null): Promise<ItemCatalogoNota[]> {
  const dto = await httpClient<ItemCatalogoDto[]>(`${RUTA}/catalogos/items`, {
    params: { search, proveedor_id: proveedorId ?? undefined },
  });
  return dto.map(aItemCatalogo);
}

/** Proveedores para el selector (búsqueda remota). Nombre: razón social o nombres. */
async function buscarProveedores(search: string): Promise<ProveedorOpcionNota[]> {
  const dto = await httpClient<ListaProveedoresDto>("/proveedores/", {
    params: { search, page: 1, size: TAMANIO_LISTA_PROVEEDORES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
  }));
}

async function listarTiposCredito(): Promise<OpcionCatalogoNota[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string; aplica_compra?: boolean }>>(
    "/tipos-credito/",
    { params: { activo: true, size: TAMANIO_LISTA_CATALOGO } },
  );
  return dto.data.filter((item) => item.aplica_compra !== false).map((item) => ({ id: item.id, nombre: item.nombre }));
}

async function listarBodegas(): Promise<OpcionCatalogoNota[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string }>>("/bodegas/", {
    params: { activo: true, size: TAMANIO_LISTA_CATALOGO },
  });
  return dto.data.map((item) => ({ id: item.id, nombre: item.nombre }));
}

async function listarFormasPago(): Promise<OpcionCatalogoNota[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string; aplica_compra?: boolean }>>("/formas-pago/");
  return dto.data.filter((item) => item.aplica_compra !== false).map((item) => ({ id: item.id, nombre: item.nombre }));
}

export const notasVentaCompraApi = {
  listarNotas,
  listarAuditoria,
  obtenerNota,
  vistaPrevia,
  crearNota,
  actualizarNota,
  eliminarNota,
  procesarNota,
  actualizarDetalles,
  ingresarStock,
  anularNota,
  descargarPdf,
  buscarItems,
  buscarProveedores,
  listarTiposCredito,
  listarBodegas,
  listarFormasPago,
};
