import type { IdentificationType, TipoRetencionProveedor, TipoPersona } from "./entities";

export const TIPO_PERSONA_OPCIONES: { value: TipoPersona; label: string }[] = [
  { value: "PERSONA_NATURAL", label: "Persona natural" },
  { value: "PERSONA_JURIDICA", label: "Persona jurídica" },
];

export function etiquetaTipoPersona(tipo: TipoPersona | string | null | undefined): string {
  if (tipo === "PERSONA_JURIDICA") {
    return "Persona jurídica";
  }
  if (tipo === "PERSONA_NATURAL") {
    return "Persona natural";
  }
  return "—";
}

export function formatRetentionLabel(retencion: TipoRetencionProveedor): string {
  return `[${retencion.tipo} ${retencion.codigoSri}] ${retencion.porcentaje}% - ${retencion.nombre}`;
}

export function formatRetentionsSummary(retenciones: TipoRetencionProveedor[]): string {
  if (!retenciones || retenciones.length === 0) {
    return "—";
  }
  return retenciones.map((item) => `[${item.tipo} ${item.codigoSri}] ${item.porcentaje}%`).join(", ");
}

/** Infiere el tipo de identificación a partir del valor guardado (10 dígitos cédula, 13 RUC, resto pasaporte). */
export function inferIdentificationType(identificacion: string): IdentificationType {
  const valor = identificacion.trim();
  if (/^[0-9]{10}$/.test(valor)) {
    return "CEDULA";
  }
  if (/^[0-9]{13}$/.test(valor)) {
    return "RUC";
  }
  return "PASAPORTE";
}
