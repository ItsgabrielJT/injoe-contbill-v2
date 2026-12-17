/* Etiquetas, tonos y opciones de notas de crédito de proveedor. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { EstadoNc, TipoNc } from "./entities";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_NC_OPCIONES: readonly { value: EstadoNc; label: string }[] = [
  { value: "BORRADOR", label: "BORRADOR" },
  { value: "PROCESADA", label: "PROCESADA" },
  { value: "ANULADA", label: "ANULADA" },
];

export const TIPO_NC_OPCIONES: readonly { value: TipoNc; label: string }[] = [
  { value: "VALORADA", label: "VALORADA" },
  { value: "DEVOLUCION", label: "DEVOLUCIÓN" },
];

const ESTADO_INFO: Record<EstadoNc, EtiquetaTono> = {
  BORRADOR: { label: "BORRADOR", tone: "neutral" },
  PROCESADA: { label: "PROCESADA", tone: "success" },
  ANULADA: { label: "ANULADA", tone: "danger" },
};

/** Estado de la nota. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoNcInfo(estado: string): EtiquetaTono {
  const tono = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return tono ?? { label: estado.toUpperCase(), tone: "neutral" };
}

export function tipoNcLabel(tipo: string): string {
  return TIPO_NC_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? tipo.toUpperCase();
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
