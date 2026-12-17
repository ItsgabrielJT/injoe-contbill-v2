"use client";

import { XIcon } from "lucide-react";
import { cn } from "@/shared/lib/utils";
import { OP_LABELS, valueShapeOf } from "./operators";
import type { AdvancedFilterCondition, AdvancedFilterField } from "./types";
import { toneChipClass, type AdvancedFilterTone } from "./tone";

export interface AdvancedFilterChipsProps {
  fields: AdvancedFilterField[];
  conditions: AdvancedFilterCondition[];
  /** Recibe el índice de la condición a quitar. */
  onRemove: (index: number) => void;
}

/** Texto del valor: "a y b" para between, etiquetas unidas para in, etiqueta del option en enum. */
function valueTextOf(cond: AdvancedFilterCondition, field: AdvancedFilterField): string {
  const labelOf = (raw: string | number) => {
    const text = String(raw);
    return field.options?.find((option) => option.value === text)?.label ?? text;
  };

  const shape = valueShapeOf(cond.op);
  if (shape === "none" || cond.value === undefined) return "";
  if (shape === "pair" && Array.isArray(cond.value)) return cond.value.map(labelOf).join(" y ");
  if (shape === "list" && Array.isArray(cond.value)) return cond.value.map(labelOf).join(", ");
  return labelOf(Array.isArray(cond.value) ? cond.value.join(", ") : cond.value);
}

/**
 * Tono del chip de una condición enum: el de su opción si todas las opciones elegidas comparten tono.
 * Campos sin tono o valores mixtos = undefined (apariencia neutral).
 */
function toneOf(cond: AdvancedFilterCondition, field: AdvancedFilterField): AdvancedFilterTone | undefined {
  if (field.type !== "enum" || cond.value === undefined) return undefined;
  const values = Array.isArray(cond.value) ? cond.value : [cond.value];
  const tones = values.map((raw) => field.options?.find((option) => option.value === String(raw))?.tone);
  const [first] = tones;
  return first !== undefined && tones.every((tone) => tone === first) ? first : undefined;
}

/** Chips de las condiciones activas del filtro avanzado, cada una con botón para quitarla. */
export function AdvancedFilterChips({ fields, conditions, onRemove }: AdvancedFilterChipsProps) {
  if (conditions.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 px-4 pb-3">
      {conditions.map((cond, index) => {
        const field = fields.find((item) => item.key === cond.field);
        if (!field) return null;
        const valueText = valueTextOf(cond, field);
        const text = [field.label, OP_LABELS[cond.op], valueText].filter(Boolean).join(" ");
        const tone = toneOf(cond, field);

        return (
          <span
            key={`${cond.field}-${cond.op}-${index}`}
            className={cn(
              tone
                ? cn(toneChipClass(tone), "gap-1 pr-1 pl-3")
                : "inline-flex items-center gap-1 rounded-full border border-border bg-muted/60 py-1 pr-1 pl-3 text-xs text-foreground",
            )}
          >
            <span className="font-medium">{text}</span>
            <button
              type="button"
              aria-label={`Quitar condición ${text}`}
              onClick={() => onRemove(index)}
              className="flex size-5 items-center justify-center rounded-full hover:bg-background"
            >
              <XIcon className="size-3" aria-hidden="true" />
            </button>
          </span>
        );
      })}
    </div>
  );
}
