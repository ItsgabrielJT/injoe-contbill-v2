/* Etiquetas, tonos y reglas de formas de cobro. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { EstadoCobro } from "./entities";
import { aFormatoOracion } from "@/shared/lib/formato";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_COBRO_OPCIONES: readonly { value: EstadoCobro; label: string }[] = [
  { value: "PROCESADO", label: "Procesado" },
  { value: "ANULADO", label: "Anulado" },
];

const ESTADO_INFO: Record<EstadoCobro, EtiquetaTono> = {
  PROCESADO: { label: "Procesado", tone: "success" },
  ANULADO: { label: "Anulado", tone: "danger" },
};

/** Estado del cobro. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoCobroInfo(estado: string): EtiquetaTono {
  return (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado] ?? {
    label: aFormatoOracion(estado),
    tone: "neutral",
  };
}

const CUOTA_INFO: Record<string, EtiquetaTono> = {
  PENDIENTE: { label: "Pendiente", tone: "info" },
  PARCIAL: { label: "Parcial", tone: "warning" },
  VENCIDA: { label: "Vencida", tone: "danger" },
  PAGADA: { label: "Pagada", tone: "success" },
  ANULADA: { label: "Anulada", tone: "danger" },
};

/** Estado de cuota (CxC). Valor desconocido: tono neutral. */
export function estadoCuotaCobroInfo(estado: string): EtiquetaTono {
  return CUOTA_INFO[estado] ?? { label: aFormatoOracion(estado), tone: "neutral" };
}

/** Códigos de forma de cobro (espejo de las reglas del backend de cobros). */
export const CODIGO_EFECTIVO = "EFE001";
export const CODIGOS_CUENTA_BANCARIA: readonly string[] = ["TRA001", "DEP001", "DBA001", "TDE001"];

/** Transferencias, depósitos, débitos y tarjetas exigen cuenta bancaria. */
export function requiereCuentaBancaria(codigo: string | undefined): boolean {
  return codigo !== undefined && CODIGOS_CUENTA_BANCARIA.includes(codigo);
}

/** Todas las formas salvo efectivo piden número de documento. */
export function requiereNumeroDocumento(codigo: string | undefined): boolean {
  return codigo !== undefined && codigo !== CODIGO_EFECTIVO;
}
