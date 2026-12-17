/* Etiquetas, tonos y opciones de notas de venta en compras. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { EstadoNota, TipoImpuesto } from "./entities";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_NOTA_OPCIONES: readonly { value: EstadoNota; label: string }[] = [
  { value: "BORRADOR", label: "BORRADOR" },
  { value: "PROCESADA", label: "PROCESADA" },
  { value: "ANULADA", label: "ANULADA" },
];

export const TIPO_IMPUESTO_OPCIONES: readonly { value: TipoImpuesto; label: string }[] = [
  { value: "15", label: "IVA 15%" },
  { value: "5", label: "IVA 5%" },
  { value: "0", label: "IVA 0%" },
  { value: "no_objeto", label: "NO OBJETO DE IVA" },
  { value: "exento_iva", label: "EXENTO DE IVA" },
];

const ESTADO_INFO: Record<EstadoNota, EtiquetaTono> = {
  BORRADOR: { label: "BORRADOR", tone: "neutral" },
  PROCESADA: { label: "PROCESADA", tone: "success" },
  ANULADA: { label: "ANULADA", tone: "danger" },
};

/** Estado de la nota. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoNotaInfo(estado: string): EtiquetaTono {
  const tono = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return tono ?? { label: estado.toUpperCase(), tone: "neutral" };
}

const CUOTA_INFO: Record<string, EtiquetaTono> = {
  PENDIENTE: { label: "PENDIENTE", tone: "info" },
  PARCIAL: { label: "PARCIAL", tone: "warning" },
  VENCIDA: { label: "VENCIDA", tone: "danger" },
  PAGADA: { label: "PAGADA", tone: "success" },
  ANULADA: { label: "ANULADA", tone: "danger" },
};

/** Estado de cuota (CxP). Valor desconocido: tono neutral. */
export function estadoCuotaInfo(estado: string): EtiquetaTono {
  return CUOTA_INFO[estado] ?? { label: estado.toUpperCase(), tone: "neutral" };
}

const STOCK_INFO: Record<string, EtiquetaTono> = {
  PENDIENTE: { label: "PENDIENTE", tone: "warning" },
  INGRESADO: { label: "INGRESADO", tone: "success" },
};

/** Columna STOCK. Vacío significa que la nota no tiene productos inventariables. */
export function stockInfo(stock: string): EtiquetaTono | null {
  if (stock === "") return null;
  return STOCK_INFO[stock] ?? { label: stock.toUpperCase(), tone: "neutral" };
}

export function tipoImpuestoLabel(tipo: string): string {
  return TIPO_IMPUESTO_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? tipo;
}
