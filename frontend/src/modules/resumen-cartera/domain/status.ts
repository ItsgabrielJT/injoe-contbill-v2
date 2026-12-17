/* Etiquetas, tonos y opciones del resumen de cartera. Funciones puras. Texto del sistema en MAYÚSCULAS. */
import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { TipoTercero } from "./entities";
import { aFormatoOracion } from "@/shared/lib/formato";

export interface EtiquetaTono {
  label: string;
  tone: DocumentStatusTone;
}

/** Semáforo de cartera: verde por vencer, amarillo 1-60, rojo desde 61. */
const CARTERA_INFO: Record<string, EtiquetaTono> = {
  POR_VENCER: { label: "Por vencer", tone: "success" },
  "1_30": { label: "1-30", tone: "warning" },
  "31_60": { label: "31-60", tone: "warning" },
  "61_90": { label: "61-90", tone: "danger" },
  MAS_90: { label: "+90", tone: "danger" },
};

/** Tramo de cartera. Valor desconocido: se muestra tal cual, tono neutral. */
export function carteraInfo(cartera: string): EtiquetaTono {
  return CARTERA_INFO[cartera] ?? { label: aFormatoOracion(cartera), tone: "neutral" };
}

const TIPO_DOCUMENTO_LABEL: Record<string, string> = {
  COM: "Compra",
  NVC: "Nota de venta de compra",
  FAC: "Factura",
};

/** Tipo de documento del comprobante (COM, NVC, FAC). Valor desconocido: se muestra tal cual. */
export function tipoDocumentoLabel(tipo: string): string {
  return TIPO_DOCUMENTO_LABEL[tipo] ?? aFormatoOracion(tipo);
}

/** Títulos de la pantalla según el tipo de tercero. */
export function tituloResumen(tipo: TipoTercero): string {
  return tipo === "clientes" ? "Resumen cartera clientes" : "Resumen cartera proveedores";
}
