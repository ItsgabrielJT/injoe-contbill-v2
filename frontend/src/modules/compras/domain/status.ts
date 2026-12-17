/* Etiquetas, tonos y opciones de compras. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { EstadoCompra, TipoImpuesto } from "./entities";
import { aFormatoOracion } from "@/shared/lib/formato";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

export const ESTADO_COMPRA_OPCIONES: readonly { value: EstadoCompra; label: string }[] = [
  { value: "BORRADOR", label: "Borrador" },
  { value: "PROCESADA", label: "Procesada" },
  { value: "ANULADA", label: "Anulada" },
];

export const TIPO_IMPUESTO_OPCIONES: readonly { value: TipoImpuesto; label: string }[] = [
  { value: "15", label: "IVA 15%" },
  { value: "5", label: "IVA 5%" },
  { value: "0", label: "IVA 0%" },
  { value: "no_objeto", label: "No objeto de IVA" },
  { value: "exento_iva", label: "Exento de IVA" },
];

const ESTADO_INFO: Record<EstadoCompra, EtiquetaTono> = {
  BORRADOR: { label: "Borrador", tone: "neutral" },
  PROCESADA: { label: "Procesada", tone: "success" },
  ANULADA: { label: "Anulada", tone: "danger" },
};

/** Estado de la compra. Valor desconocido: se muestra tal cual, tono neutral. */
export function estadoCompraInfo(estado: string): EtiquetaTono {
  const info = (ESTADO_COMPRA_OPCIONES as readonly { value: string; label: string }[]).find(
    (opcion) => opcion.value === estado,
  );
  const tono = (ESTADO_INFO as Record<string, EtiquetaTono | undefined>)[estado];
  return tono ?? { label: info?.label ?? aFormatoOracion(estado), tone: "neutral" };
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

export function tipoImpuestoLabel(tipo: string): string {
  return TIPO_IMPUESTO_OPCIONES.find((opcion) => opcion.value === tipo)?.label ?? tipo;
}
