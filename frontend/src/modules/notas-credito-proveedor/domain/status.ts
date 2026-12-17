/* Etiquetas, tonos y opciones de notas de crédito de proveedor. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { EstadoNc, TipoNc } from "./entities";
import { aFormatoOracion } from "@/shared/lib/formato";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_NC_OPCIONES: readonly { value: EstadoNc; label: string }[] = [
  { value: "BORRADOR", label: "Borrador" },
  { value: "PROCESADA", label: "Procesada" },
  { value: "ANULADA", label: "Anulada" },
];

export const TIPO_NC_OPCIONES: readonly { value: TipoNc; label: string }[] = [
  { value: "VALORADA", label: "Valorada" },
  { value: "DEVOLUCION", label: "Devolución" },
];

const ESTADO_INFO: Record<EstadoNc, EtiquetaTono> = {
  BORRADOR: { label: "Borrador", tone: "neutral" },
  PROCESADA: { label: "Procesada", tone: "success" },
  ANULADA: { label: "Anulada", tone: "danger" },
};

/** Estado de la nota. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoNcInfo(estado: string): EtiquetaTono {
  const tono = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return tono ?? { label: aFormatoOracion(estado), tone: "neutral" };
}

export function tipoNcLabel(tipo: string): string {
  return TIPO_NC_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? aFormatoOracion(tipo);
}

const CUOTA_INFO: Record<string, EtiquetaTono> = {
  PENDIENTE: { label: "Pendiente", tone: "info" },
  PARCIAL: { label: "Parcial", tone: "warning" },
  VENCIDA: { label: "Vencida", tone: "danger" },
  PAGADA: { label: "Pagada", tone: "success" },
  ANULADA: { label: "Anulada", tone: "danger" },
};

/** Estado de cuota (CxP). Valor desconocido: tono neutral. */
export function estadoCuotaInfo(estado: string): EtiquetaTono {
  return CUOTA_INFO[estado] ?? { label: aFormatoOracion(estado), tone: "neutral" };
}
