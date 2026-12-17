import { httpClient, httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import type {
  AnulacionCompra,
  AuditoriaCompra,
  BanderasCompra,
  CompraInput,
  ConsultaCompras,
  CuotaCompra,
  CuotaPrevista,
  DefaultsProveedorCompra,
  ConfirmarImportacionInput,
  DetalleCompra,
  FilaAuditoriaCompra,
  FilaCompra,
  HomologacionProveedor,
  ItemCatalogoCompra,
  ItemCompra,
  ItemCompraInput,
  LineaIngresoCompra,
  LineaImportada,
  VistaPreviaImportacion,
  ListadoAuditoriaCompras,
  ListadoCompras,
  MovimientoCompra,
  OpcionCatalogo,
  ProcesarCompraInput,
  ProveedorOpcion,
  RetencionCompra,
  TipoRetencionCompra,
  TotalesCompras,
  TotalesDetalleCompra,
  VistaPreviaCompra,
} from "../domain/entities";

/* DTOs del contrato FastAPI (/compras y catálogos). Viven solo en infraestructura. */

/** Los montos llegan como texto (Decimal serializado) o como número. */
type NumericoDto = number | string | null | undefined;

const RUTA = "/compras";
const TAMANIO_LISTA_CATALOGO = 200;
const TAMANIO_LISTA_PROVEEDORES = 25;

/** Ruta del export (la tabla le pasa el endpoint a ExportButtons; el formato va en `formato`). */
export const COMPRAS_EXPORTAR_ENDPOINT = `${RUTA}/exportar`;

interface FilaCompraDto {
  id: number;
  numero_documento: string;
  proveedor_id: number;
  proveedor_nombre: string;
  proveedor_identificacion: string;
  fecha_emision: string;
  fecha_autorizacion_sri: string | null;
  tipo_compra_codigo: string | null;
  tipo_compra_descripcion: string | null;
  tipo_credito_nombre: string | null;
  subtotal: NumericoDto;
  imponible: NumericoDto;
  imponible_0: NumericoDto;
  porcentaje: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
  estado: string;
}

interface TotalesListadoDto {
  subtotal: NumericoDto;
  imponible: NumericoDto;
  imponible_0: NumericoDto;
  iva: NumericoDto;
  total: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
  saldo: NumericoDto;
}

interface ListaComprasDto {
  data: FilaCompraDto[];
  total: number;
  page: number;
  size: number;
  pages: number;
  totales: TotalesListadoDto;
}

interface FilaAuditoriaDto {
  id: number;
  numero_documento: string;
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
  cantidad_devuelta?: NumericoDto;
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

interface RetencionDto {
  id: number | null;
  tipo_retencion_id: number;
  tipo: string | null;
  codigo_sri: string | null;
  nombre: string | null;
  base_imponible: NumericoDto;
  porcentaje: NumericoDto;
  valor_retenido: NumericoDto;
}

interface CuotaDto {
  id: number;
  numero_cuota: number;
  fecha_emision: string;
  fecha_vencimiento: string;
  monto: NumericoDto;
  pagado: NumericoDto;
  retencion: NumericoDto;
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

interface DetalleCompraDto {
  id: number;
  numero_documento: string;
  estado: string;
  proveedor: { id: number; nombre: string; identificacion: string };
  fecha_emision: string;
  fecha_vencimiento: string | null;
  fecha_pago: string | null;
  fecha_autorizacion_sri: string | null;
  numero_autorizacion: string | null;
  tipo_credito: { id: number; nombre: string } | null;
  sustento: { id: number; codigo: string; descripcion: string } | null;
  bodega: { id: number; nombre: string } | null;
  forma_pago: { id: number; nombre: string } | null;
  notas: string | null;
  terminos: string | null;
  porcentaje: NumericoDto;
  totales: TotalesDto;
  descuento: NumericoDto;
  items: ItemDto[];
  retenciones: RetencionDto[];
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
  retenciones: RetencionDto[];
  cronograma: { numero_cuota: number; fecha_vencimiento: string; monto: NumericoDto; retencion: NumericoDto; saldo: NumericoDto }[];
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

interface SugerenciaImportacionDto {
  origen: "TABLA" | "CODIGO" | null;
  homologacion_id: number | null;
  producto_id: number | null;
  servicio_id: number | null;
  nombre: string | null;
}

interface LineaImportadaDto {
  indice: number;
  codigo_principal: string | null;
  descripcion: string;
  cantidad: NumericoDto;
  precio_unitario: NumericoDto;
  descuento: NumericoDto;
  descuento_porcentaje: NumericoDto;
  subtotal: NumericoDto;
  codigo_tarifa: string | null;
  tipo_impuesto: string | null;
  sugerencia: SugerenciaImportacionDto;
}

interface VistaPreviaImportacionDto {
  formato: "XML" | "RIDE";
  xml_content: string | null;
  clave_acceso: string | null;
  numero_autorizacion: string | null;
  fecha_autorizacion_sri: string | null;
  numero_documento: string;
  fecha_emision: string;
  emisor: { ruc: string; razon_social: string };
  comprador_identificacion: string | null;
  proveedor: { id: number; identificacion: string; nombres: string; activo: boolean } | null;
  proveedor_nuevo: { identificacion: string; nombres: string; razon_social: string | null; tipo_persona: string | null } | null;
  totales: {
    subtotal_15: NumericoDto;
    iva_15: NumericoDto;
    subtotal_5: NumericoDto;
    iva_5: NumericoDto;
    subtotal_0: NumericoDto;
    subtotal_objeto: NumericoDto;
    subtotal_exento: NumericoDto;
    descuento: NumericoDto;
    total: NumericoDto;
  };
  lineas: LineaImportadaDto[];
  advertencias: string[];
}

interface HomologacionDto {
  id: number;
  proveedor_id: number;
  codigo_proveedor: string;
  producto_id: number | null;
  servicio_id: number | null;
  nombre: string;
  origen: string | null;
}

function aNumero(valor: NumericoDto): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(String(valor).replace("%", "").trim());
  return Number.isFinite(numero) ? numero : 0;
}

function aTotalesListado(dto: TotalesListadoDto): TotalesCompras {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
  };
}

function aFila(dto: FilaCompraDto): FilaCompra {
  return {
    id: dto.id,
    numeroDocumento: dto.numero_documento,
    proveedorId: dto.proveedor_id,
    proveedorNombre: dto.proveedor_nombre,
    proveedorIdentificacion: dto.proveedor_identificacion,
    fechaEmision: dto.fecha_emision,
    fechaAutorizacionSri: dto.fecha_autorizacion_sri,
    tipoCompraCodigo: dto.tipo_compra_codigo,
    tipoCompraDescripcion: dto.tipo_compra_descripcion,
    tipoCreditoNombre: dto.tipo_credito_nombre,
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    porcentaje: aNumero(dto.porcentaje),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    estado: dto.estado as FilaCompra["estado"],
  };
}

function aAuditoria(dto: AuditoriaDto): AuditoriaCompra {
  return {
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aFilaAuditoria(dto: FilaAuditoriaDto): FilaAuditoriaCompra {
  return {
    id: dto.id,
    numeroDocumento: dto.numero_documento,
    estado: dto.estado as FilaAuditoriaCompra["estado"],
    creadoPor: dto.creado_por,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por,
    eliminadoEn: dto.eliminado_en,
  };
}

function aItem(dto: ItemDto): ItemCompra {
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
    tipoImpuesto: dto.tipo_impuesto as ItemCompra["tipoImpuesto"],
    subtotal: aNumero(dto.subtotal),
    ivaAmount: aNumero(dto.iva_amount),
    total: aNumero(dto.total),
    movimientoInventarioId: dto.movimiento_inventario_id,
    inventarioIngresadoEn: dto.inventario_ingresado_en,
    cantidadDevuelta: dto.cantidad_devuelta === undefined || dto.cantidad_devuelta === null ? null : aNumero(dto.cantidad_devuelta),
  };
}

function aRetencion(dto: RetencionDto): RetencionCompra {
  return {
    id: dto.id,
    tipoRetencionId: dto.tipo_retencion_id,
    tipo: dto.tipo,
    codigoSri: dto.codigo_sri,
    nombre: dto.nombre,
    baseImponible: aNumero(dto.base_imponible),
    porcentaje: aNumero(dto.porcentaje),
    valorRetenido: aNumero(dto.valor_retenido),
  };
}

function aCuota(dto: CuotaDto): CuotaCompra {
  return {
    id: dto.id,
    numeroCuota: dto.numero_cuota,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    monto: aNumero(dto.monto),
    pagado: aNumero(dto.pagado),
    retencion: aNumero(dto.retencion),
    saldo: aNumero(dto.saldo),
    estado: dto.estado,
  };
}

function aMovimiento(dto: MovimientoDto): MovimientoCompra {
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

function aAnulacion(dto: AnulacionDto | null): AnulacionCompra | null {
  return dto ? { motivo: dto.motivo, usuario: dto.usuario, fecha: dto.fecha } : null;
}

function aBanderas(dto: BanderasDto): BanderasCompra {
  return {
    puedeEditar: dto.puede_editar,
    puedeProcesar: dto.puede_procesar,
    puedeIngresarStock: dto.puede_ingresar_stock,
    puedeAnular: dto.puede_anular,
    puedeEliminar: dto.puede_eliminar,
  };
}

function aTotalesDetalle(dto: TotalesDto): TotalesDetalleCompra {
  return {
    subtotal: aNumero(dto.subtotal),
    imponible: aNumero(dto.imponible),
    imponible0: aNumero(dto.imponible_0),
    iva: aNumero(dto.iva),
    total: aNumero(dto.total),
  };
}

/** El backend manda la tarifa como texto ("15%", "MIXTO"): MIXTO no es un número. */
function aEtiquetaPorcentaje(valor: NumericoDto): string {
  if (valor === null || valor === undefined || valor === "") return "";
  if (typeof valor === "number") return `${valor}%`;
  return String(valor).trim();
}

function aDetalle(dto: DetalleCompraDto): DetalleCompra {
  return {
    id: dto.id,
    numeroDocumento: dto.numero_documento,
    estado: dto.estado as DetalleCompra["estado"],
    proveedor: { id: dto.proveedor.id, nombre: dto.proveedor.nombre, identificacion: dto.proveedor.identificacion },
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    fechaPago: dto.fecha_pago,
    fechaAutorizacionSri: dto.fecha_autorizacion_sri,
    numeroAutorizacion: dto.numero_autorizacion,
    tipoCredito: dto.tipo_credito,
    sustento: dto.sustento,
    bodega: dto.bodega,
    formaPago: dto.forma_pago,
    notas: dto.notas,
    terminos: dto.terminos,
    porcentaje: aNumero(dto.porcentaje),
    porcentajeEtiqueta: aEtiquetaPorcentaje(dto.porcentaje),
    totales: aTotalesDetalle(dto.totales),
    descuento: aNumero(dto.descuento),
    items: dto.items.map(aItem),
    retenciones: dto.retenciones.map(aRetencion),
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

function aVistaPrevia(dto: VistaPreviaDto): VistaPreviaCompra {
  return {
    totales: aTotalesDetalle(dto.totales),
    lineas: dto.lineas.map(aItem),
    retenciones: dto.retenciones.map(aRetencion),
    cronograma: dto.cronograma.map(
      (cuota): CuotaPrevista => ({
        numeroCuota: cuota.numero_cuota,
        fechaVencimiento: cuota.fecha_vencimiento,
        monto: aNumero(cuota.monto),
        retencion: aNumero(cuota.retencion),
        saldo: aNumero(cuota.saldo),
      }),
    ),
  };
}

function aItemCatalogo(dto: ItemCatalogoDto): ItemCatalogoCompra {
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
function parametrosListado(consulta: ConsultaCompras): QueryParams {
  return {
    page: consulta.page,
    size: consulta.size,
    search: consulta.search,
    sort: consulta.sort,
    filters: consulta.filters,
    estado: consulta.estado,
    proveedor_id: consulta.proveedorId,
    tipo_credito_id: consulta.tipoCreditoId,
    emision_desde: consulta.emisionDesde,
    emision_hasta: consulta.emisionHasta,
  };
}

/** Cuerpo de crear o editar borrador (snake_case). El backend recalcula los totales. */
function aBodyCompra(input: CompraInput): Record<string, unknown> {
  return {
    numero_documento: input.numeroDocumento,
    proveedor_id: input.proveedorId,
    fecha_emision: input.fechaEmision,
    fecha_vencimiento: input.fechaVencimiento || null,
    fecha_pago: input.fechaPago || null,
    tipo_credito_id: input.tipoCreditoId,
    sustento_tributario_id: input.sustentoTributarioId,
    bodega_id: input.bodegaId,
    forma_pago_id: input.formaPagoId,
    numero_autorizacion: input.numeroAutorizacion || null,
    notas: input.notas || null,
    terminos: input.terminos || null,
    retenciones_ids: input.retencionesIds,
    items: input.items.map(aBodyItem),
  };
}

function aBodyItem(item: ItemCompraInput): Record<string, unknown> {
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

function aLineaImportada(dto: LineaImportadaDto): LineaImportada {
  return {
    indice: dto.indice,
    codigoPrincipal: dto.codigo_principal,
    descripcion: dto.descripcion,
    cantidad: aNumero(dto.cantidad),
    precioUnitario: aNumero(dto.precio_unitario),
    descuento: aNumero(dto.descuento),
    descuentoPorcentaje: aNumero(dto.descuento_porcentaje),
    subtotal: aNumero(dto.subtotal),
    codigoTarifa: dto.codigo_tarifa,
    tipoImpuesto: dto.tipo_impuesto as LineaImportada["tipoImpuesto"],
    sugerencia: {
      origen: dto.sugerencia.origen,
      homologacionId: dto.sugerencia.homologacion_id,
      productoId: dto.sugerencia.producto_id,
      servicioId: dto.sugerencia.servicio_id,
      nombre: dto.sugerencia.nombre,
    },
  };
}

function aVistaPreviaImportacion(dto: VistaPreviaImportacionDto): VistaPreviaImportacion {
  return {
    formato: dto.formato,
    xmlContent: dto.xml_content,
    claveAcceso: dto.clave_acceso,
    numeroAutorizacion: dto.numero_autorizacion,
    fechaAutorizacionSri: dto.fecha_autorizacion_sri,
    numeroDocumento: dto.numero_documento,
    fechaEmision: dto.fecha_emision,
    emisor: { ruc: dto.emisor.ruc, razonSocial: dto.emisor.razon_social },
    compradorIdentificacion: dto.comprador_identificacion,
    proveedor: dto.proveedor,
    proveedorNuevo: dto.proveedor_nuevo
      ? {
          identificacion: dto.proveedor_nuevo.identificacion,
          nombres: dto.proveedor_nuevo.nombres,
          razonSocial: dto.proveedor_nuevo.razon_social,
          tipoPersona: dto.proveedor_nuevo.tipo_persona,
        }
      : null,
    totales: {
      subtotal15: aNumero(dto.totales.subtotal_15),
      iva15: aNumero(dto.totales.iva_15),
      subtotal5: aNumero(dto.totales.subtotal_5),
      iva5: aNumero(dto.totales.iva_5),
      subtotal0: aNumero(dto.totales.subtotal_0),
      subtotalObjeto: aNumero(dto.totales.subtotal_objeto),
      subtotalExento: aNumero(dto.totales.subtotal_exento),
      descuento: aNumero(dto.totales.descuento),
      total: aNumero(dto.totales.total),
    },
    lineas: dto.lineas.map(aLineaImportada),
    advertencias: dto.advertencias,
  };
}

/** Cuerpo de confirmación: los opcionales vacíos se omiten. */
function aBodyConfirmarImportacion(input: ConfirmarImportacionInput): Record<string, unknown> {
  const body: Record<string, unknown> = {
    numero_documento: input.numeroDocumento,
    fecha_emision: input.fechaEmision,
    lineas: input.lineas.map((linea) => {
      const item: Record<string, unknown> = {
        descripcion: linea.descripcion,
        cantidad: linea.cantidad,
        precio_unitario: linea.precioUnitario,
        descuento_porcentaje: linea.descuentoPorcentaje,
        tipo_impuesto: linea.tipoImpuesto,
        producto_id: linea.productoId,
        servicio_id: linea.servicioId,
        recordar_homologacion: linea.recordarHomologacion,
      };
      if (linea.codigoPrincipal) item.codigo_principal = linea.codigoPrincipal;
      if (linea.bodegaId !== null) item.bodega_id = linea.bodegaId;
      return item;
    }),
  };
  if (input.xmlContent) body.xml_content = input.xmlContent;
  if (input.claveAcceso) body.clave_acceso = input.claveAcceso;
  if (input.numeroAutorizacion) body.numero_autorizacion = input.numeroAutorizacion;
  if (input.fechaAutorizacionSri) body.fecha_autorizacion_sri = input.fechaAutorizacionSri;
  if (input.proveedorId !== null) body.proveedor_id = input.proveedorId;
  if (input.proveedorNuevo) {
    const nuevo = input.proveedorNuevo;
    body.proveedor_nuevo = {
      identificacion: nuevo.identificacion,
      nombres: nuevo.nombres,
      razon_social: nuevo.razonSocial,
      tipo_persona: nuevo.tipoPersona,
      direccion: nuevo.direccion,
      telefono: nuevo.telefono,
      correo: nuevo.correo,
    };
  }
  if (input.bodegaId !== null) body.bodega_id = input.bodegaId;
  if (input.tipoCreditoId !== null) body.tipo_credito_id = input.tipoCreditoId;
  if (input.sustentoTributarioId !== null) body.sustento_tributario_id = input.sustentoTributarioId;
  if (input.notas) body.notas = input.notas;
  return body;
}

/** Sube un XML o RIDE (PDF) y devuelve la vista previa para revisar antes de confirmar. */
async function previsualizarImportacion(archivo: File): Promise<VistaPreviaImportacion> {
  const form = new FormData();
  form.append("archivo", archivo);
  const dto = await httpClient<VistaPreviaImportacionDto>(`${RUTA}/importar/previsualizar`, { method: "POST", body: form });
  return aVistaPreviaImportacion(dto);
}

/** Crea la compra desde la revisión (201 con el detalle). */
async function confirmarImportacion(input: ConfirmarImportacionInput): Promise<DetalleCompra> {
  return aDetalle(
    await httpClient<DetalleCompraDto>(`${RUTA}/importar/confirmar`, {
      method: "POST",
      body: aBodyConfirmarImportacion(input),
    }),
  );
}

/** Homologaciones guardadas; filtro opcional por proveedor. */
async function listarHomologaciones(proveedorId: number | null): Promise<HomologacionProveedor[]> {
  const dto = await httpClient<HomologacionDto[]>(`${RUTA}/homologaciones`, {
    params: { proveedor_id: proveedorId ?? undefined },
  });
  return dto.map((item) => ({
    id: item.id,
    proveedorId: item.proveedor_id,
    codigoProveedor: item.codigo_proveedor,
    productoId: item.producto_id,
    servicioId: item.servicio_id,
    nombre: item.nombre,
    origen: item.origen,
  }));
}

async function eliminarHomologacion(id: number): Promise<void> {
  await httpClient<void>(`${RUTA}/homologaciones/${id}`, { method: "DELETE" });
}

async function listarCompras(consulta: ConsultaCompras): Promise<ListadoCompras> {
  const dto = await httpClient<ListaComprasDto>(`${RUTA}/`, { params: parametrosListado(consulta) });
  return {
    items: dto.data.map(aFila),
    total: dto.total,
    page: dto.page,
    size: dto.size,
    totales: aTotalesListado(dto.totales),
  };
}

async function listarAuditoria(params: { page: number; size: number; search?: string }): Promise<ListadoAuditoriaCompras> {
  const dto = await httpClient<ListaAuditoriaDto>(`${RUTA}/auditoria`, {
    params: { page: params.page, size: params.size, search: params.search },
  });
  return { items: dto.data.map(aFilaAuditoria), total: dto.total, page: dto.page, size: dto.size };
}

async function obtenerCompra(id: number): Promise<DetalleCompra> {
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/${id}`));
}

async function vistaPrevia(input: CompraInput): Promise<VistaPreviaCompra> {
  const dto = await httpClient<VistaPreviaDto>(`${RUTA}/vista-previa`, {
    method: "POST",
    body: aBodyCompra(input),
  });
  return aVistaPrevia(dto);
}

async function crearCompra(input: CompraInput): Promise<DetalleCompra> {
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/`, { method: "POST", body: aBodyCompra(input) }));
}

async function actualizarCompra(id: number, input: CompraInput): Promise<DetalleCompra> {
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/${id}`, { method: "PUT", body: aBodyCompra(input) }));
}

async function eliminarCompra(id: number): Promise<void> {
  await httpClient<void>(`${RUTA}/${id}`, { method: "DELETE" });
}

/** PATCH de detalles de una compra (notas, autorización, sustento y retenciones). */
async function actualizarDetalles(
  id: number,
  detalles: { notas?: string | null; numeroAutorizacion?: string | null; fechaAutorizacionSri?: string | null; sustentoTributarioId?: number | null; retencionesIds?: number[] },
): Promise<DetalleCompra> {
  const body = {
    notas: detalles.notas,
    numero_autorizacion: detalles.numeroAutorizacion,
    fecha_autorizacion_sri: detalles.fechaAutorizacionSri ? `${detalles.fechaAutorizacionSri}T00:00:00` : undefined,
    sustento_tributario_id: detalles.sustentoTributarioId,
    retenciones_ids: detalles.retencionesIds,
  };
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/${id}/detalles`, { method: "PATCH", body }));
}

/** Procesa el borrador: autorización SRI y fecha. El backend crea cuotas CxP y guarda retenciones. */
async function procesarCompra(id: number, datos: ProcesarCompraInput): Promise<DetalleCompra> {
  return aDetalle(
    await httpClient<DetalleCompraDto>(`${RUTA}/${id}/procesar`, {
      method: "POST",
      body: {
        numero_autorizacion: datos.numeroAutorizacion,
        fecha_autorizacion_sri: `${datos.fechaAutorizacionSri}T00:00:00`,
      },
    }),
  );
}

async function ingresarStock(id: number, lineas: LineaIngresoCompra[]): Promise<DetalleCompra> {
  const body = { lineas: lineas.map((linea) => ({ item_id: linea.itemId, bodega_id: linea.bodegaId })) };
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/${id}/ingresar-stock`, { method: "POST", body }));
}

async function anularCompra(id: number, motivo: string): Promise<DetalleCompra> {
  return aDetalle(await httpClient<DetalleCompraDto>(`${RUTA}/${id}/anular`, { method: "POST", body: { motivo } }));
}

/** PDF de la compra (descarga). */
async function descargarPdf(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/pdf`);
}

/** PDF de retención (documento interno, no válido ante el SRI). */
async function descargarPdfRetencion(id: number): Promise<void> {
  await httpDescargar(`${RUTA}/${id}/retencion/pdf`);
}

/** Ítems de compra (productos y servicios) para el selector. Con proveedor, trae su precio de compra. */
async function buscarItems(search: string, proveedorId: number | null): Promise<ItemCatalogoCompra[]> {
  const dto = await httpClient<ItemCatalogoDto[]>(`${RUTA}/catalogos/items`, {
    params: { search, proveedor_id: proveedorId ?? undefined },
  });
  return dto.map(aItemCatalogo);
}

/** Proveedores para el selector (búsqueda remota). Nombre: razón social o nombres. */
async function buscarProveedores(search: string): Promise<ProveedorOpcion[]> {
  const dto = await httpClient<ListaProveedoresDto>("/proveedores/", {
    params: { search, page: 1, size: TAMANIO_LISTA_PROVEEDORES },
  });
  return dto.data.map((item) => ({
    id: item.id,
    nombre: item.razon_social || item.nombres,
    identificacion: item.identificacion,
  }));
}

async function listarTiposCredito(): Promise<OpcionCatalogo[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string; aplica_compra?: boolean }>>(
    "/tipos-credito/",
    { params: { activo: true, size: TAMANIO_LISTA_CATALOGO } },
  );
  return dto.data.filter((item) => item.aplica_compra !== false).map((item) => ({ id: item.id, nombre: item.nombre }));
}

async function listarSustentos(): Promise<OpcionCatalogo[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; codigo: string; descripcion: string }>>(
    "/sustentos-tributarios/",
    { params: { activo: true, size: TAMANIO_LISTA_CATALOGO } },
  );
  return dto.data.map((item) => ({ id: item.id, nombre: `${item.codigo} · ${item.descripcion}` }));
}

async function listarBodegas(): Promise<OpcionCatalogo[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string }>>("/bodegas/", {
    params: { activo: true, size: TAMANIO_LISTA_CATALOGO },
  });
  return dto.data.map((item) => ({ id: item.id, nombre: item.nombre }));
}

async function listarFormasPago(): Promise<OpcionCatalogo[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; nombre: string; aplica_compra?: boolean }>>("/formas-pago/");
  return dto.data.filter((item) => item.aplica_compra !== false).map((item) => ({ id: item.id, nombre: item.nombre }));
}

interface DefaultsProveedorDto {
  es_agente_retencion: boolean;
  direccion: string | null;
  tipos_retencion: Array<{ id: number; tipo: string; codigo_sri: string; porcentaje: NumericoDto; nombre: string }>;
}

/** Dirección y retenciones del proveedor para precargar el borrador (vacías si la empresa no es agente). */
async function obtenerDefaultsProveedor(proveedorId: number): Promise<DefaultsProveedorCompra> {
  const dto = await httpClient<DefaultsProveedorDto>(`${RUTA}/catalogos/defaults`, {
    params: { proveedor_id: proveedorId },
  });
  return {
    esAgenteRetencion: dto.es_agente_retencion,
    direccion: dto.direccion ?? null,
    tiposRetencion: dto.tipos_retencion.map((item) => ({
      id: item.id,
      tipo: item.tipo,
      codigoSri: item.codigo_sri,
      porcentaje: aNumero(item.porcentaje),
      nombre: item.nombre,
    })),
  };
}

async function listarTiposRetencion(): Promise<TipoRetencionCompra[]> {
  const dto = await httpClient<ListaCatalogoDto<{ id: number; tipo: string; codigo_sri: string; porcentaje: NumericoDto; nombre: string }>>(
    "/tipos-retencion/",
    { params: { activo: true, size: TAMANIO_LISTA_CATALOGO } },
  );
  return dto.data.map((item) => ({
    id: item.id,
    tipo: item.tipo,
    codigoSri: item.codigo_sri,
    porcentaje: aNumero(item.porcentaje),
    nombre: item.nombre,
  }));
}

export const comprasApi = {
  previsualizarImportacion,
  confirmarImportacion,
  listarHomologaciones,
  eliminarHomologacion,
  listarCompras,
  listarAuditoria,
  obtenerCompra,
  vistaPrevia,
  crearCompra,
  actualizarCompra,
  eliminarCompra,
  actualizarDetalles,
  procesarCompra,
  ingresarStock,
  anularCompra,
  descargarPdf,
  descargarPdfRetencion,
  buscarItems,
  buscarProveedores,
  listarTiposCredito,
  listarSustentos,
  listarBodegas,
  listarFormasPago,
  listarTiposRetencion,
  obtenerDefaultsProveedor,
};
