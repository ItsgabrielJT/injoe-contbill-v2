/* Estados de documentos (compras, facturas, cuotas, etc.): etiqueta y tono del chip. Funciones puras. */

export type DocumentStatusTone = "neutral" | "info" | "success" | "warning" | "danger";

/** Clase CSS del chip según el tono (ver `.chip--*` en globals.css). */
export const TONE_CHIP_CLASS: Record<DocumentStatusTone, string> = {
  neutral: "chip chip--neutral",
  info: "chip chip--info",
  success: "chip chip--success",
  warning: "chip chip--warning",
  danger: "chip chip--danger",
};

export interface DocumentStatusInfo {
  label: string;
  tone: DocumentStatusTone;
}

/** Estados canónicos de documentos. Las etiquetas son texto del sistema (primera letra mayúscula). */
export const DOCUMENT_STATUS: Record<string, DocumentStatusInfo> = {
  DRAFT: { label: "Borrador", tone: "neutral" },
  PENDING: { label: "Pendiente", tone: "info" },
  IN_PROCESS: { label: "En proceso SRI", tone: "info" },
  PARTIAL: { label: "Parcial", tone: "warning" },
  PROCESSED: { label: "Procesada", tone: "success" },
  AUTHORIZED: { label: "Autorizada", tone: "success" },
  PAID: { label: "Pagada", tone: "success" },
  SETTLED: { label: "Liquidada", tone: "success" },
  REJECTED: { label: "Rechazada", tone: "danger" },
  CANCELLED: { label: "Anulada", tone: "danger" },
  DISCARDED: { label: "Cancelada", tone: "neutral" },
  OVERDUE: { label: "Vencida", tone: "danger" },
};

/**
 * Devuelve etiqueta y tono de un estado canónico.
 * Clave desconocida: la etiqueta es `fallbackLabel` (o la propia clave) y el tono es neutral.
 */
export function documentStatus(key: string, fallbackLabel?: string): DocumentStatusInfo {
  if (Object.prototype.hasOwnProperty.call(DOCUMENT_STATUS, key)) {
    return DOCUMENT_STATUS[key];
  }
  return { label: fallbackLabel ?? key, tone: "neutral" };
}
