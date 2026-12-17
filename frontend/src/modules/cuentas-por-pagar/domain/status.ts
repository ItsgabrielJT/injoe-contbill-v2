/* Etiquetas, tonos y opciones de cuentas por pagar. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { CarteraCxp, EstadoCxp, TipoDocumentoCxp } from "./entities";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_OPCIONES: readonly { value: EstadoCxp; label: string }[] = [
  { value: "PENDIENTE", label: "PENDIENTE" },
  { value: "PARCIAL", label: "PARCIAL" },
  { value: "VENCIDA", label: "VENCIDA" },
  { value: "PAGADA", label: "PAGADA" },
  { value: "ANULADA", label: "ANULADA" },
];

export const CARTERA_OPCIONES: readonly { value: CarteraCxp; label: string }[] = [
  { value: "POR_VENCER", label: "POR VENCER" },
  { value: "1_30", label: "1-30 DÍAS" },
  { value: "31_60", label: "31-60 DÍAS" },
  { value: "61_90", label: "61-90 DÍAS" },
  { value: "MAS_90", label: "+90 DÍAS" },
];

export const TIPO_DOCUMENTO_OPCIONES: readonly { value: TipoDocumentoCxp; label: string }[] = [
  { value: "COM", label: "COMPRA" },
  { value: "NVC", label: "NOTA DE VENTA DE COMPRA" },
];

const ESTADO_INFO: Record<EstadoCxp, EtiquetaTono> = {
  PENDIENTE: { label: "PENDIENTE", tone: "info" },
  PARCIAL: { label: "PARCIAL", tone: "warning" },
  VENCIDA: { label: "VENCIDA", tone: "danger" },
  PAGADA: { label: "PAGADA", tone: "success" },
  ANULADA: { label: "ANULADA", tone: "danger" },
};

/** Semáforo de cartera: verde por vencer, amarillo 1-60, rojo desde 61. */
const CARTERA_INFO: Record<CarteraCxp, EtiquetaTono> = {
  POR_VENCER: { label: "POR VENCER", tone: "success" },
  "1_30": { label: "1-30", tone: "warning" },
  "31_60": { label: "31-60", tone: "warning" },
  "61_90": { label: "61-90", tone: "danger" },
  MAS_90: { label: "+90", tone: "danger" },
};

/** Estado de la cuota o del documento. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoInfo(estado: string): EtiquetaTono {
  const info = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return info ?? { label: estado.toUpperCase(), tone: "neutral" };
}

/** Tramo de cartera. Valor desconocido: se muestra tal cual, tono neutral. */
export function carteraInfo(cartera: string): EtiquetaTono {
  const info = (CARTERA_INFO as Record<string, EtiquetaTono | undefined>)[cartera];
  return info ?? { label: cartera.toUpperCase(), tone: "neutral" };
}

export function tipoDocumentoLabel(tipo: TipoDocumentoCxp): string {
  return TIPO_DOCUMENTO_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? tipo;
}

/** Nombre del campo cambiado en el cronograma, en MAYÚSCULAS. */
export function campoCambioLabel(campo: string): string {
  if (campo === "monto") return "$ CUOTA";
  if (campo === "fecha_vencimiento") return "FECHA VENCE";
  return campo.toUpperCase();
}
