/* Valores del formulario de compra: esquema zod, límites decimales, conversión a CompraInput. */
import { z } from "zod";
import type {
  CompraInput,
  DetalleCompra,
  ItemCompraInput,
  TipoImpuesto,
  TipoRetencionCompra,
} from "../../domain/entities";

export interface LimitesDecimal {
  enteros: number;
  decimales: number;
  max?: number;
}

export const LIMITE_CANTIDAD: LimitesDecimal = { enteros: 12, decimales: 6 };
export const LIMITE_PRECIO: LimitesDecimal = { enteros: 12, decimales: 6 };
export const LIMITE_DESCUENTO: LimitesDecimal = { enteros: 3, decimales: 2, max: 100 };
export const TIPOS_IMPUESTO = ["0", "5", "15", "no_objeto", "exento_iva"] as const;
export const NUMERO_DOCUMENTO_MAX = 40;

const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;

/** Texto dentro de los límites: solo dígitos y un punto decimal. */
export function decimalDentroDeLimites(valor: string, limites: LimitesDecimal): boolean {
  if (!/^\d*\.?\d*$/.test(valor)) return false;
  const [entero = "", decimal = ""] = valor.split(".");
  return entero.length <= limites.enteros && decimal.length <= limites.decimales;
}

/** Acepta solo dígitos y un punto dentro de los límites; si no, conserva el valor anterior. */
export function aceptarDecimal(siguiente: string, previo: string, limites: LimitesDecimal): string {
  const limpio = siguiente.replace(/[^\d.]/g, "");
  const posicionPunto = limpio.indexOf(".");
  const normalizado =
    posicionPunto === -1 ? limpio : `${limpio.slice(0, posicionPunto + 1)}${limpio.slice(posicionPunto + 1).replace(/\./g, "")}`;
  return decimalDentroDeLimites(normalizado, limites) ? normalizado : previo;
}

/** Número o null si el texto está vacío o no es numérico. */
export function numeroDeTexto(valor: string): number | null {
  if (valor.trim() === "") return null;
  const numero = Number(valor);
  return Number.isFinite(numero) ? numero : null;
}

const itemEsquema = z
  .object({
    productoId: z.number().nullable(),
    servicioId: z.number().nullable(),
    nombre: z.string(),
    codigo: z.string().max(50, "Máximo 50 caracteres"),
    descripcion: z.string().max(500, "Máximo 500 caracteres"),
    bodegaId: z.number().nullable(),
    cantidad: z
      .string()
      .refine((valor) => decimalDentroDeLimites(valor, LIMITE_CANTIDAD) && (numeroDeTexto(valor) ?? 0) > 0, "La cantidad debe ser mayor que 0"),
    precioUnitario: z
      .string()
      .refine((valor) => valor !== "" && decimalDentroDeLimites(valor, LIMITE_PRECIO), "El precio no es válido"),
    descuentoPorcentaje: z
      .string()
      .refine(
        (valor) =>
          valor === "" ||
          (decimalDentroDeLimites(valor, LIMITE_DESCUENTO) && (numeroDeTexto(valor) ?? 0) <= (LIMITE_DESCUENTO.max ?? 100)),
        "El descuento debe estar entre 0 y 100",
      ),
    tipoImpuesto: z.enum(TIPOS_IMPUESTO),
  })
  .refine((item) => item.productoId !== null || item.servicioId !== null, {
    message: "Seleccione un producto o servicio",
    path: ["nombre"],
  });

/** Fila de retención del proveedor/borrador. `aplica` decide si se envía. */
export const filaRetencionEsquema = z.object({
  tipoRetencionId: z.number(),
  tipo: z.string(),
  codigoSri: z.string(),
  nombre: z.string(),
  porcentaje: z.number(),
  aplica: z.boolean(),
});

export const compraFormEsquema = z.object({
  numeroDocumento: z.string().trim().min(1, "El número de documento es obligatorio").max(NUMERO_DOCUMENTO_MAX, "Máximo 40 caracteres"),
  proveedorId: z.number().nullable().refine((valor) => Boolean(valor), "Seleccione un proveedor"),
  proveedorNombre: z.string(),
  fechaEmision: z.string().regex(PATRON_FECHA, "La fecha de emisión es obligatoria"),
  fechaVencimiento: z.string(),
  fechaPago: z.string(),
  tipoCreditoId: z.number().nullable(),
  sustentoTributarioId: z.number().nullable(),
  bodegaId: z.number().nullable(),
  formaPagoId: z.number().nullable(),
  numeroAutorizacion: z.string().max(60, "Máximo 60 caracteres"),
  notas: z.string().max(1000, "Máximo 1000 caracteres"),
  terminos: z.string().max(1000, "Máximo 1000 caracteres"),
  retenciones: z.array(filaRetencionEsquema),
  items: z.array(itemEsquema).min(1, "Agrega al menos un producto o servicio.").max(200, "Máximo 200 ítems"),
});

export type CompraFormValues = z.infer<typeof compraFormEsquema>;
export type CompraItemValues = CompraFormValues["items"][number];
export type FilaRetencionValores = z.infer<typeof filaRetencionEsquema>;

/** Fecha de hoy en zona local, YYYY-MM-DD. */
export function hoyLocal(): string {
  const hoy = new Date();
  const mes = String(hoy.getMonth() + 1).padStart(2, "0");
  const dia = String(hoy.getDate()).padStart(2, "0");
  return `${hoy.getFullYear()}-${mes}-${dia}`;
}

export function mayus(valor: string): string {
  return valor.trim().toUpperCase();
}

function opcionalTexto(valor: string): string | null {
  const limpio = mayus(valor);
  return limpio === "" ? null : limpio;
}

function opcionalFecha(valor: string): string | null {
  return valor === "" ? null : valor;
}

export function esTipoImpuesto(valor: string): valor is TipoImpuesto {
  return (TIPOS_IMPUESTO as readonly string[]).includes(valor);
}

export function filaRetencionDesdeTipo(tipo: TipoRetencionCompra, aplica: boolean): FilaRetencionValores {
  return {
    tipoRetencionId: tipo.id,
    tipo: tipo.tipo,
    codigoSri: tipo.codigoSri,
    nombre: tipo.nombre,
    porcentaje: tipo.porcentaje,
    aplica,
  };
}

export function valoresIniciales(detalle: DetalleCompra | null): CompraFormValues {
  if (!detalle) {
    return {
      numeroDocumento: "",
      proveedorId: null,
      proveedorNombre: "",
      fechaEmision: hoyLocal(),
      fechaVencimiento: "",
      fechaPago: "",
      tipoCreditoId: null,
      sustentoTributarioId: null,
      bodegaId: null,
      formaPagoId: null,
      numeroAutorizacion: "",
      notas: "",
      terminos: "",
      retenciones: [],
      items: [],
    };
  }
  return {
    numeroDocumento: detalle.numeroDocumento,
    proveedorId: detalle.proveedor.id,
    proveedorNombre: detalle.proveedor.nombre,
    fechaEmision: detalle.fechaEmision,
    fechaVencimiento: detalle.fechaVencimiento ?? "",
    fechaPago: detalle.fechaPago ?? "",
    tipoCreditoId: detalle.tipoCredito?.id ?? null,
    sustentoTributarioId: detalle.sustento?.id ?? null,
    bodegaId: detalle.bodega?.id ?? null,
    formaPagoId: detalle.formaPago?.id ?? null,
    numeroAutorizacion: detalle.numeroAutorizacion ?? "",
    notas: detalle.notas ?? "",
    terminos: detalle.terminos ?? "",
    retenciones: detalle.retenciones.map((retencion) => ({
      tipoRetencionId: retencion.tipoRetencionId,
      tipo: retencion.tipo ?? "",
      codigoSri: retencion.codigoSri ?? "",
      nombre: retencion.nombre ?? "",
      porcentaje: retencion.porcentaje,
      aplica: true,
    })),
    items: detalle.items.map((item) => ({
      productoId: item.productoId,
      servicioId: item.servicioId,
      nombre: item.descripcion,
      codigo: item.codigo ?? "",
      descripcion: item.descripcion,
      bodegaId: item.bodegaId,
      cantidad: String(item.cantidad),
      precioUnitario: String(item.precioUnitario),
      descuentoPorcentaje: String(item.descuentoPorcentaje),
      tipoImpuesto: esTipoImpuesto(item.tipoImpuesto) ? item.tipoImpuesto : "15",
    })),
  };
}

/**
 * Convierte los valores en el cuerpo de borrador. Solo se llama con valores válidos.
 * Sin agente de retención, `retenciones_ids` va vacío aunque haya filas.
 */
export function aEntrada(valores: CompraFormValues, esAgenteRetencion: boolean): CompraInput {
  return {
    numeroDocumento: mayus(valores.numeroDocumento),
    proveedorId: valores.proveedorId ?? 0,
    fechaEmision: valores.fechaEmision,
    fechaVencimiento: opcionalFecha(valores.fechaVencimiento),
    fechaPago: opcionalFecha(valores.fechaPago),
    tipoCreditoId: valores.tipoCreditoId,
    sustentoTributarioId: valores.sustentoTributarioId,
    bodegaId: valores.bodegaId,
    formaPagoId: valores.formaPagoId,
    numeroAutorizacion: opcionalTexto(valores.numeroAutorizacion),
    notas: opcionalTexto(valores.notas),
    terminos: opcionalTexto(valores.terminos),
    retencionesIds: esAgenteRetencion ? valores.retenciones.filter((fila) => fila.aplica).map((fila) => fila.tipoRetencionId) : [],
    items: valores.items.map(
      (item): ItemCompraInput => ({
        productoId: item.productoId,
        servicioId: item.servicioId,
        bodegaId: item.bodegaId,
        codigo: opcionalTexto(item.codigo),
        // El backend exige descripción en cada línea: si falta, se usa el nombre del catálogo.
        descripcion: opcionalTexto(item.descripcion) ?? opcionalTexto(item.nombre),
        cantidad: item.cantidad,
        precioUnitario: item.precioUnitario,
        descuentoPorcentaje: item.descuentoPorcentaje === "" ? "0" : item.descuentoPorcentaje,
        tipoImpuesto: item.tipoImpuesto,
      }),
    ),
  };
}
