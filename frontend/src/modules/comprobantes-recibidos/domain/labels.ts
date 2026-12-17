import type { DocumentStatusTone } from "@/shared/lib/document-status";
import type { AccionEvento, EstadoComprobante, EstadoCarga, EstadoLineaJob } from "./entities";

/* Etiquetas y opciones del módulo. Texto del sistema en formato oración. */

export const ESTADO_COMPROBANTE_INFO: Record<EstadoComprobante, { label: string; tone: DocumentStatusTone }> = {
  PENDIENTE: { label: "Pendiente", tone: "warning" },
  PROCESADO: { label: "Procesado", tone: "info" },
  HOMOLOGADO: { label: "Homologado", tone: "success" },
  REGISTRADO: { label: "Registrado", tone: "neutral" },
};

export const ESTADO_COMPROBANTE_OPCIONES: { value: EstadoComprobante; label: string }[] = (
  ["PENDIENTE", "PROCESADO", "HOMOLOGADO", "REGISTRADO"] as const
).map((value) => ({ value, label: ESTADO_COMPROBANTE_INFO[value].label }));

export const ESTADO_LINEA_LABELS: Record<EstadoLineaJob, string> = {
  PENDIENTE: "Pendiente",
  CREADO: "Creado",
  OMITIDO: "Omitido",
  ERROR: "Error",
};

export const ESTADO_CARGA_INFO: Record<EstadoCarga, { label: string; className: string }> = {
  CREADO: { label: "Creado", className: "chip chip--success" },
  OMITIDO: { label: "Omitido", className: "chip chip--neutral" },
  ERROR: { label: "Error", className: "chip chip--danger" },
};

/** Nombres de acción de auditoría (texto del sistema). */
export const ACCION_LABELS: Record<AccionEvento, string> = {
  CARGAR: "Carga",
  HOMOLOGAR: "Homologación",
  DESHACER_HOMOLOGACION: "Homologación deshecha",
  REGISTRAR_PROVEEDOR: "Proveedor registrado",
  ELIMINAR: "Eliminación",
  ENVIAR_COMPRAS: "Envío a compras",
  RECONSULTAR_XML: "XML reconsultado",
};

/** Clave de acceso del SRI: exactamente 49 dígitos. */
export const PATRON_CLAVE_ACCESO = /^\d{49}$/;
export const MENSAJE_CLAVE_ACCESO = "La clave de acceso debe tener 49 dígitos";

export const MAX_ARCHIVOS_XML = 20;
export const MAX_CLAVES_ACCESO = 50;
export const MAX_BYTES_TXT = 2 * 1024 * 1024;
export const MAX_FILAS_LOTE_HOMOLOGACION = 500;

/** codigoPorcentaje del SRI con equivalente en el tipo de IVA de injoe. */
const TIPO_IVA_POR_CODIGO: Record<string, "0" | "5" | "15" | "no_objeto" | "exento_iva"> = {
  "0": "0",
  "4": "15",
  "5": "5",
  "6": "no_objeto",
  "7": "exento_iva",
};

/**
 * Tipo de IVA sugerido para un producto nuevo a partir del ítem. Sin equivalente (tarifas 2, 3, 8, 10): null,
 * y el usuario debe elegirlo en el formulario.
 */
export function tipoImpuestoSugerido(codigoPorcentaje: string | null, tarifa: number): "0" | "5" | "15" | "no_objeto" | "exento_iva" | null {
  if (codigoPorcentaje !== null) {
    return TIPO_IVA_POR_CODIGO[codigoPorcentaje] ?? null;
  }
  if (tarifa === 15) return "15";
  if (tarifa === 5) return "5";
  return "0";
}
