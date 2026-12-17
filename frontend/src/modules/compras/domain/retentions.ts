/* Cálculo de retenciones de compra en vivo (espejo de la regla 9 de la spec). El backend es la autoridad. Funciones puras. */
import { redondearDinero } from "./calculations";

export type TipoRetencionKind = "RENTA" | "IVA";

/** Clase de la retención según su tipo del catálogo: IVA si es IVA, en cualquier otro caso RENTA. */
export function tipoRetencionKind(tipo: string | null | undefined): TipoRetencionKind {
  return tipo === "IVA" ? "IVA" : "RENTA";
}

/** Bases de retención: RENTA = subtotal sin impuestos (después de descuento); IVA = IVA total. */
export interface BasesRetencion {
  subtotalSinImpuestos: number;
  ivaTotal: number;
}

/** Base y valor retenido: valor = base × porcentaje / 100, half-up a 2 decimales. */
export function calcularRetencion(kind: TipoRetencionKind, porcentaje: number, bases: BasesRetencion): { base: number; valor: number } {
  const base = redondearDinero(kind === "IVA" ? bases.ivaTotal : bases.subtotalSinImpuestos);
  return { base, valor: redondearDinero((base * porcentaje) / 100) };
}
