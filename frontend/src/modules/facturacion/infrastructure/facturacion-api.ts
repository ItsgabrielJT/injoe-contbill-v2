import { httpClient } from "@/shared/infrastructure/http/http-client";
import type { TipoImpuesto } from "@/modules/inventario/domain/entities";
import type {
  AnulacionFactura,
  CobroFactura,
  CronogramaFactura,
  CuentasPorCobrarFactura,
  EstadoFactura,
  EstadisticasFactura,
  Factura,
  FacturaInput,
  FormaPago,
  ItemFactura,
  MovimientoFactura,
  TipoCreditoVenta,
  TipoReceptor,
  TotalesFactura,
} from "@/modules/facturacion/domain/entities";

interface MovimientoDto {
  id: number;
  codigo: string;
  tipo: string;
  bodega_id: number;
  bodega_nombre: string | null;
  fecha: string | null;
  descripcion: string;
  usuario: string | null;
  motivo: string | null;
  movimiento_reversado_id: number | null;
  lineas: Array<{ producto: string; cantidad: number | string }>;
}

interface CuentasDto {
  total: number | string;
  pagado: number | string;
  saldo: number | string;
  cuotas: Array<{
    id: number;
    numero_cuota: number;
    fecha_vencimiento: string;
    monto: number | string;
    pagado: number | string;
    saldo: number | string;
    estado: string;
  }>;
}

interface CobroDto {
  cuota_id: number;
  referencia: string;
  fecha: string;
  monto: number | string;
  estado: string;
  cobro_id: number;
  numero: number;
  numero_cuota: number;
}

interface AnulacionDto {
  motivo: string;
  anulado_en: string | null;
  anulado_por: number | null;
  anulado_por_nombre: string | null;
}

interface ItemDto {
  id: number;
  producto_id: number | null;
  servicio_id: number | null;
  descripcion: string;
  codigo: string | null;
  cantidad: number | string;
  precio_unitario: number | string;
  descuento_porcentaje: number | string;
  aplica_iva: boolean;
  tipo_impuesto: TipoImpuesto;
  bodega_id?: number | null;
  bodega_nombre?: string | null;
  aplica_inventario?: boolean;
  subtotal: number | string;
  iva_amount: number | string;
  total: number | string;
}

interface FacturaDto {
  id: number;
  numero: string;
  tipo_receptor: TipoReceptor;
  estado: EstadoFactura;
  cliente_id: number | null;
  forma_pago_id: number | null;
  fecha_emision: string;
  fecha_vencimiento: string | null;
  fecha_pago: string | null;
  fecha_autorizacion: string | null;
  clave_acceso: string | null;
  xml_content: string | null;
  reason_error: string | null;
  numero_autorizacion?: string | null;
  subtotal_15: number | string;
  subtotal_5: number | string;
  subtotal_0: number | string;
  subtotal_objeto: number | string;
  subtotal_exento: number | string;
  iva_15: number | string;
  iva_5: number | string;
  iva_0?: number | string;
  subtotal?: number | string;
  descuento: number | string;
  total: number | string;
  notas: string | null;
  terminos: string | null;
  cliente_nombres: string | null;
  cliente_identificacion: string | null;
  cliente_correo: string | null;
  cliente_direccion?: string | null;
  cliente_telefono?: string | null;
  forma_pago_nombre: string | null;
  forma_pago_sri_codigo?: string | null;
  items: ItemDto[];
  tipo_credito_id?: number | null;
  cuentas_cobrar_generadas_en?: string | null;
  error_cuentas_cobrar?: string | null;
  error_inventario?: string | null;
  reintentar_automaticos?: boolean;
  motivo_anulacion?: string | null;
  anulado_en?: string | null;
  anulado_por?: number | null;
  salida_inventario?: MovimientoDto[];
  reverso_inventario?: MovimientoDto[];
  cuentas_por_cobrar?: CuentasDto | null;
  cobros_aplicados?: CobroDto[];
  anulacion?: AnulacionDto | null;
}

function mapMovimiento(dto: MovimientoDto): MovimientoFactura {
  return {
    id: dto.id,
    codigo: dto.codigo,
    tipo: dto.tipo,
    bodegaId: dto.bodega_id,
    bodegaNombre: dto.bodega_nombre,
    fecha: dto.fecha,
    descripcion: dto.descripcion,
    usuario: dto.usuario,
    motivo: dto.motivo,
    movimientoReversadoId: dto.movimiento_reversado_id,
    lineas: dto.lineas.map((linea) => ({ producto: linea.producto, cantidad: n(linea.cantidad) })),
  };
}

function mapCuentas(dto: CuentasDto): CuentasPorCobrarFactura {
  return {
    total: n(dto.total),
    pagado: n(dto.pagado),
    saldo: n(dto.saldo),
    cuotas: dto.cuotas.map((cuota) => ({
      id: cuota.id,
      numeroCuota: cuota.numero_cuota,
      fechaVencimiento: cuota.fecha_vencimiento,
      monto: n(cuota.monto),
      pagado: n(cuota.pagado),
      saldo: n(cuota.saldo),
      estado: cuota.estado,
    })),
  };
}

function mapCobro(dto: CobroDto): CobroFactura {
  return {
    cuotaId: dto.cuota_id,
    referencia: dto.referencia,
    fecha: dto.fecha,
    monto: n(dto.monto),
    estado: dto.estado,
    cobroId: dto.cobro_id,
    numero: dto.numero,
    numeroCuota: dto.numero_cuota,
  };
}

function mapAnulacion(dto: AnulacionDto): AnulacionFactura {
  return {
    motivo: dto.motivo,
    anuladoEn: dto.anulado_en,
    anuladoPor: dto.anulado_por,
    anuladoPorNombre: dto.anulado_por_nombre,
  };
}

function n(valor: number | string | null | undefined): number {
  return Number(valor || 0);
}

function mapItem(dto: ItemDto): ItemFactura {
  return {
    id: dto.id,
    productoId: dto.producto_id,
    servicioId: dto.servicio_id,
    descripcion: dto.descripcion,
    codigo: dto.codigo,
    cantidad: n(dto.cantidad),
    precioUnitario: n(dto.precio_unitario),
    descuentoPorcentaje: n(dto.descuento_porcentaje),
    aplicaIva: dto.aplica_iva,
    tipoImpuesto: dto.tipo_impuesto,
    bodegaId: dto.bodega_id ?? null,
    bodegaNombre: dto.bodega_nombre ?? null,
    aplicaInventario: dto.aplica_inventario ?? Boolean(dto.producto_id),
    subtotal: n(dto.subtotal),
    ivaAmount: n(dto.iva_amount),
    total: n(dto.total),
  };
}

function mapFactura(dto: FacturaDto): Factura {
  return {
    id: dto.id,
    numero: dto.numero,
    tipoReceptor: dto.tipo_receptor,
    estado: dto.estado,
    clienteId: dto.cliente_id,
    formaPagoId: dto.forma_pago_id,
    fechaEmision: dto.fecha_emision,
    fechaVencimiento: dto.fecha_vencimiento,
    fechaPago: dto.fecha_pago,
    fechaAutorizacion: dto.fecha_autorizacion,
    claveAcceso: dto.clave_acceso,
    xmlContent: dto.xml_content,
    reasonError: dto.reason_error,
    numeroAutorizacion: dto.numero_autorizacion ?? null,
    subtotal15: n(dto.subtotal_15),
    subtotal5: n(dto.subtotal_5),
    subtotal0: n(dto.subtotal_0),
    subtotalObjeto: n(dto.subtotal_objeto),
    subtotalExento: n(dto.subtotal_exento),
    iva15: n(dto.iva_15),
    iva5: n(dto.iva_5),
    iva0: n(dto.iva_0),
    subtotal: dto.subtotal != null && dto.subtotal !== ""
      ? n(dto.subtotal)
      : n(dto.subtotal_15) + n(dto.subtotal_5) + n(dto.subtotal_0) + n(dto.subtotal_objeto) + n(dto.subtotal_exento),
    descuento: n(dto.descuento),
    total: n(dto.total),
    notas: dto.notas,
    terminos: dto.terminos,
    clienteNombres: dto.cliente_nombres,
    clienteIdentificacion: dto.cliente_identificacion,
    clienteCorreo: dto.cliente_correo,
    clienteDireccion: dto.cliente_direccion ?? null,
    clienteTelefono: dto.cliente_telefono ?? null,
    formaPagoNombre: dto.forma_pago_nombre,
    formaPagoSriCodigo: dto.forma_pago_sri_codigo ?? null,
    items: (dto.items || []).map(mapItem),
    tipoCreditoId: dto.tipo_credito_id ?? null,
    cuentasCobrarGeneradasEn: dto.cuentas_cobrar_generadas_en ?? null,
    errorCuentasCobrar: dto.error_cuentas_cobrar ?? null,
    errorInventario: dto.error_inventario ?? null,
    reintentarAutomaticos: Boolean(dto.reintentar_automaticos),
    motivoAnulacion: dto.motivo_anulacion ?? null,
    anuladoEn: dto.anulado_en ?? null,
    anuladoPor: dto.anulado_por ?? null,
    ...(dto.salida_inventario ? { salidaInventario: dto.salida_inventario.map(mapMovimiento) } : {}),
    ...(dto.reverso_inventario ? { reversoInventario: dto.reverso_inventario.map(mapMovimiento) } : {}),
    ...(dto.cuentas_por_cobrar !== undefined
      ? { cuentasPorCobrar: dto.cuentas_por_cobrar ? mapCuentas(dto.cuentas_por_cobrar) : null }
      : {}),
    ...(dto.cobros_aplicados ? { cobrosAplicados: dto.cobros_aplicados.map(mapCobro) } : {}),
    ...(dto.anulacion !== undefined ? { anulacion: dto.anulacion ? mapAnulacion(dto.anulacion) : null } : {}),
  };
}

export interface FiltrosFactura {
  page?: number;
  size?: number;
  search?: string;
  estado?: EstadoFactura;
  cliente_id?: number;
  fecha_desde?: string;
  fecha_hasta?: string;
  /** JSON del Filtro avanzado (lista de {field, op, value}). */
  filters?: string;
  /** "campo" o "-campo" (orden del servidor). */
  sort?: string;
}

function queryFacturas(params: FiltrosFactura): URLSearchParams {
  const query = new URLSearchParams();
  if (params.page) query.set("page", String(params.page));
  if (params.size) query.set("size", String(params.size));
  if (params.search) query.set("search", params.search);
  if (params.estado) query.set("estado", params.estado);
  if (params.cliente_id) query.set("cliente_id", String(params.cliente_id));
  if (params.fecha_desde) query.set("fecha_desde", params.fecha_desde);
  if (params.fecha_hasta) query.set("fecha_hasta", params.fecha_hasta);
  if (params.filters) query.set("filters", params.filters);
  if (params.sort) query.set("sort", params.sort);
  return query;
}

function mapTotales(dto?: { cantidad: number; subtotal: number | string; iva_15: number | string; iva_5: number | string; iva_0: number | string; total: number | string } | null): TotalesFactura {
  return {
    cantidad: Number(dto?.cantidad || 0),
    subtotal: n(dto?.subtotal),
    iva15: n(dto?.iva_15),
    iva5: n(dto?.iva_5),
    iva0: n(dto?.iva_0),
    total: n(dto?.total),
  };
}

export async function listarFacturas(token: string, params: FiltrosFactura = {}) {
  const resp = await httpClient<{
    data: FacturaDto[];
    total: number;
    page: number;
    size: number;
    pages: number;
    totales?: { cantidad: number; subtotal: number | string; iva_15: number | string; iva_5: number | string; iva_0: number | string; total: number | string };
  }>(`/facturas/?${queryFacturas(params).toString()}`, { token });
  return { ...resp, data: resp.data.map(mapFactura), totales: mapTotales(resp.totales) };
}

export async function listarFacturasReporte(token: string, params: Omit<FiltrosFactura, "page" | "size"> = {}): Promise<Factura[]> {
  const filas: Factura[] = [];
  let page = 1;
  let pages = 1;
  while (page <= pages) {
    const resp = await listarFacturas(token, { ...params, page, size: 200 });
    filas.push(...resp.data);
    pages = resp.pages || 1;
    page += 1;
  }
  return filas;
}

export async function obtenerFactura(token: string, id: number): Promise<Factura> {
  const resp = await httpClient<{ data: FacturaDto }>(`/facturas/${id}`, { token });
  return mapFactura(resp.data);
}

export async function guardarFactura(token: string, body: FacturaInput, id?: number): Promise<Factura> {
  const resp = await httpClient<{ data: FacturaDto }>(id ? `/facturas/${id}` : `/facturas/`, {
    method: id ? "PUT" : "POST",
    token,
    body,
  });
  return mapFactura(resp.data);
}

export async function eliminarFactura(token: string, id: number): Promise<void> {
  await httpClient(`/facturas/${id}`, { method: "DELETE", token });
}

export async function enviarSri(token: string, id: number): Promise<Factura> {
  const resp = await httpClient<{ data: FacturaDto }>(`/facturas/${id}/enviar-sri`, { method: "POST", token });
  return mapFactura(resp.data);
}

/** Cancela (anula) la factura. El motivo es obligatorio; con cobros vigentes el backend responde 409. */
export async function cancelarFactura(token: string, id: number, motivo: string): Promise<Factura> {
  const resp = await httpClient<{ data: FacturaDto }>(`/facturas/${id}/cancelar`, { method: "POST", token, body: { motivo } });
  return mapFactura(resp.data);
}

/** Reintenta la salida de inventario y/o las cuentas por cobrar que fallaron tras autorizar. */
export async function reintentarAutomaticosFactura(token: string, id: number): Promise<Factura> {
  const resp = await httpClient<{ data: FacturaDto }>(`/facturas/${id}/reintentar-automaticos`, { method: "POST", token });
  return mapFactura(resp.data);
}

/** Vista previa del cronograma con el mismo cuerpo que se envía al crear la factura. No guarda nada. */
export async function cronogramaVistaPrevia(token: string, body: FacturaInput): Promise<CronogramaFactura> {
  const resp = await httpClient<{
    data: {
      total: number | string;
      tipo_credito_id: number | null;
      cuotas: Array<{ numero_cuota: number; fecha_vencimiento: string; monto: number | string }>;
    };
  }>(`/facturas/cronograma-vista-previa`, { method: "POST", token, body });
  return {
    total: n(resp.data.total),
    tipoCreditoId: resp.data.tipo_credito_id,
    cuotas: resp.data.cuotas.map((cuota) => ({
      numeroCuota: cuota.numero_cuota,
      fechaVencimiento: cuota.fecha_vencimiento,
      monto: n(cuota.monto),
    })),
  };
}

/** Tipos de crédito que aplican a venta y están activos. */
export async function listarTiposCreditoVenta(token: string): Promise<TipoCreditoVenta[]> {
  const resp = await httpClient<{
    data: Array<{ id: number; nombre: string; cuotas: number; periodicidad: "MENSUAL" | "SEMANAL"; aplica_venta: boolean; activo: boolean }>;
  }>(`/tipos-credito/?activo=true&size=200`, { token });
  return resp.data
    .filter((item) => item.aplica_venta && item.activo)
    .map((item) => ({ id: item.id, nombre: item.nombre, cuotas: item.cuotas, periodicidad: item.periodicidad }));
}

export async function obtenerEstadisticas(
  token: string,
  params: { fecha_desde?: string; fecha_hasta?: string; cliente_id?: number } = {},
): Promise<EstadisticasFactura> {
  const query = new URLSearchParams();
  if (params.fecha_desde) query.set("fecha_desde", params.fecha_desde);
  if (params.fecha_hasta) query.set("fecha_hasta", params.fecha_hasta);
  if (params.cliente_id) query.set("cliente_id", String(params.cliente_id));
  const resp = await httpClient<{
    data: {
      fecha_desde: string | null;
      fecha_hasta: string | null;
      por_estado: Array<{ estado: EstadoFactura; cantidad: number; subtotal: number | string; iva_15: number | string; iva_5: number | string; iva_0: number | string; total: number | string; numeros: string[] }>;
      totales: { cantidad: number; subtotal: number | string; iva_15: number | string; iva_5: number | string; iva_0: number | string; total: number | string };
      por_impuesto: Array<{ tasa: number; subtotal: number | string; iva: number | string; total: number | string }>;
    };
  }>(`/facturas/estadisticas?${query.toString()}`, { token });
  return {
    fechaDesde: resp.data.fecha_desde,
    fechaHasta: resp.data.fecha_hasta,
    porEstado: resp.data.por_estado.map((fila) => ({
      estado: fila.estado,
      cantidad: Number(fila.cantidad || 0),
      subtotal: n(fila.subtotal),
      iva15: n(fila.iva_15),
      iva5: n(fila.iva_5),
      iva0: n(fila.iva_0),
      total: n(fila.total),
      numeros: fila.numeros || [],
    })),
    totales: mapTotales(resp.data.totales),
    porImpuesto: resp.data.por_impuesto.map((fila) => ({
      tasa: fila.tasa,
      subtotal: n(fila.subtotal),
      iva: n(fila.iva),
      total: n(fila.total),
    })),
  };
}

export async function listarFormasPago(token: string): Promise<FormaPago[]> {
  const resp = await httpClient<{ data: Array<{ id: number; codigo: string; nombre: string; forma_pago_sri_codigo: string | null }> }>(`/formas-pago/`, { token });
  return resp.data.map((item) => ({
    id: item.id,
    codigo: item.codigo,
    nombre: item.nombre,
    formaPagoSriCodigo: item.forma_pago_sri_codigo,
  }));
}
