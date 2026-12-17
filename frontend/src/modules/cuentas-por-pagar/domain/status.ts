/* Etiquetas, tonos y opciones de cuentas por pagar. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { CarteraCxp, EstadoCxp, TipoDocumentoCxp } from "./entities";
import { aFormatoOracion } from "@/shared/lib/formato";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_OPCIONES: readonly { value: EstadoCxp; label: string }[] = [
  { value: "PENDIENTE", label: "Pendiente" },
  { value: "PARCIAL", label: "Parcial" },
  { value: "VENCIDA", label: "Vencida" },
  { value: "PAGADA", label: "Pagada" },
  { value: "ANULADA", label: "Anulada" },
];

export const CARTERA_OPCIONES: readonly { value: CarteraCxp; label: string }[] = [
  { value: "POR_VENCER", label: "Por vencer" },
  { value: "1_30", label: "1-30 días" },
  { value: "31_60", label: "31-60 días" },
  { value: "61_90", label: "61-90 días" },
  { value: "MAS_90", label: "+90 días" },
];

export const TIPO_DOCUMENTO_OPCIONES: readonly { value: TipoDocumentoCxp; label: string }[] = [
  { value: "COM", label: "Compra" },
  { value: "NVC", label: "Nota de venta de compra" },
];

const ESTADO_INFO: Record<EstadoCxp, EtiquetaTono> = {
  PENDIENTE: { label: "Pendiente", tone: "info" },
  PARCIAL: { label: "Parcial", tone: "warning" },
  VENCIDA: { label: "Vencida", tone: "danger" },
  PAGADA: { label: "Pagada", tone: "success" },
  ANULADA: { label: "Anulada", tone: "danger" },
};

/** Semáforo de cartera: verde por vencer, amarillo 1-60, rojo desde 61. */
const CARTERA_INFO: Record<CarteraCxp, EtiquetaTono> = {
  POR_VENCER: { label: "Por vencer", tone: "success" },
  "1_30": { label: "1-30", tone: "warning" },
  "31_60": { label: "31-60", tone: "warning" },
  "61_90": { label: "61-90", tone: "danger" },
  MAS_90: { label: "+90", tone: "danger" },
};

/** Estado de la cuota o del documento. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoInfo(estado: string): EtiquetaTono {
  const info = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return info ?? { label: aFormatoOracion(estado), tone: "neutral" };
}

/** Tramo de cartera. Valor desconocido: se muestra tal cual, tono neutral. */
export function carteraInfo(cartera: string): EtiquetaTono {
  const info = (CARTERA_INFO as Record<string, EtiquetaTono | undefined>)[cartera];
  return info ?? { label: aFormatoOracion(cartera), tone: "neutral" };
}

export function tipoDocumentoLabel(tipo: TipoDocumentoCxp): string {
  return TIPO_DOCUMENTO_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? tipo;
}

/** Nombre del campo cambiado en el cronograma, en MAYÚSCULAS. */
export function campoCambioLabel(campo: string): string {
  if (campo === "monto") return "$ cuota";
  if (campo === "fecha_vencimiento") return "Fecha vence";
  return aFormatoOracion(campo);
}
