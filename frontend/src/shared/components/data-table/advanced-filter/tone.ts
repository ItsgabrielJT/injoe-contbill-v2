/** Tono visual de una opción enum. Mismos nombres que los modificadores `.chip--*` de globals.css. */
export type AdvancedFilterTone = "neutral" | "info" | "success" | "warning" | "danger";

/** Clases del chip de una opción con tono (`.chip` + `.chip--{tono}`). */
export function toneChipClass(tone: AdvancedFilterTone): string {
  return `chip chip--${tone}`;
}
