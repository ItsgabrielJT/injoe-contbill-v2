"use client";

import { PlusIcon, SlidersHorizontalIcon, XIcon } from "lucide-react";
import { useId, useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { SimpleSelect } from "@/shared/components/simple-select";
import { Button } from "@/shared/components/ui/button";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/shared/components/ui/popover";
import { toUpperInputValue } from "@/shared/lib/text";
import { cn } from "@/shared/lib/utils";
import { fieldControlClass } from "@/shared/components/field-styles";
import { OPS_BY_TYPE, OP_LABELS, valueShapeOf } from "./operators";
import { MAX_CONDITIONS, normalizeRawCondition } from "./serialize";
import { toneChipClass } from "./tone";
import type { AdvancedFilterCondition, AdvancedFilterField, AdvancedFilterOp } from "./types";

export interface AdvancedFilterPopoverProps {
  fields: AdvancedFilterField[];
  /** Condiciones aplicadas (valor de la URL). */
  conditions: AdvancedFilterCondition[];
  /** Recibe solo las condiciones completas al pulsar "Aplicar". */
  onChange: (conditions: AdvancedFilterCondition[]) => void;
}

/** Condición en edición: el valor puede estar incompleto o en texto crudo hasta "Aplicar". */
interface DraftCondition {
  field: string;
  op: AdvancedFilterOp;
  value?: unknown;
}

interface ValueEditorProps {
  id: string;
  field: AdvancedFilterField;
  cond: DraftCondition;
  onValueChange: (value: unknown) => void;
}

const INPUT_TYPE_BY_FIELD = { number: "number", date: "date", text: "text" } as const;

function textValueOf(value: unknown): string {
  return typeof value === "string" || typeof value === "number" ? String(value) : "";
}

/** Control del valor según el tipo del campo y la forma que pide el operador. */
function ValueEditor({ id, field, cond, onValueChange }: ValueEditorProps) {
  const shape = valueShapeOf(cond.op);
  if (shape === "none") return null;

  if (field.type === "enum") {
    const options = field.options ?? [];
    if (shape === "single") {
      return (
        <SimpleSelect
          id={`${id}-value`}
          options={options}
          value={typeof cond.value === "string" ? cond.value : null}
          placeholder="Seleccionar"
          onChange={(next) => onValueChange(next ?? undefined)}
          className="min-w-0 flex-1"
        />
      );
    }
    const selected = Array.isArray(cond.value) ? cond.value.map(String) : [];
    return (
      <div role="group" aria-label={field.label} className="flex max-h-40 w-full flex-col gap-2 overflow-y-auto">
        {options.map((option) => {
          const optionId = `${id}-${option.value}`;
          return (
            <div key={option.value} className="flex items-center gap-2">
              <Checkbox
                id={optionId}
                checked={selected.includes(option.value)}
                onCheckedChange={(checked) =>
                  onValueChange(
                    checked
                      ? [...selected.filter((item) => item !== option.value), option.value]
                      : selected.filter((item) => item !== option.value),
                  )
                }
              />
              <Label htmlFor={optionId} className="text-sm font-normal">
                {option.tone ? <span className={toneChipClass(option.tone)}>{option.label}</span> : option.label}
              </Label>
            </div>
          );
        })}
      </div>
    );
  }

  const inputType = INPUT_TYPE_BY_FIELD[field.type];
  const isText = field.type === "text";

  const renderInput = (value: string, onChange: (next: string) => void, ariaLabel: string, inputId: string) => (
    <Input
      id={inputId}
      type={inputType}
      aria-label={ariaLabel}
      value={value}
      className={cn(fieldControlClass, "min-w-0 flex-1")}
      onChange={(event) => {
        if (isText) {
          toUpperInputValue(event.currentTarget);
          onChange(event.currentTarget.value.toUpperCase());
          return;
        }
        onChange(event.currentTarget.value);
      }}
    />
  );

  if (shape === "single") {
    return renderInput(textValueOf(cond.value), (next) => onValueChange(next), field.label, `${id}-value`);
  }

  const pair = Array.isArray(cond.value) ? cond.value : [];
  const setAt = (index: number, next: string) => {
    const updated = [textValueOf(pair[0]), textValueOf(pair[1])];
    updated[index] = next;
    onValueChange(updated);
  };
  return (
    <div className="flex min-w-0 flex-1 items-center gap-2">
      {renderInput(textValueOf(pair[0]), (next) => setAt(0, next), `${field.label} desde`, `${id}-from`)}
      <span className="text-xs text-muted-foreground">y</span>
      {renderInput(textValueOf(pair[1]), (next) => setAt(1, next), `${field.label} hasta`, `${id}-to`)}
    </div>
  );
}

/** Popover del Filtro avanzado: borrador local de condiciones; "Aplicar" llama a onChange. */
export function AdvancedFilterPopover({ fields, conditions, onChange }: AdvancedFilterPopoverProps) {
  const baseId = useId();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<DraftCondition[]>([]);

  const fieldsByKey = new Map(fields.map((field) => [field.key, field]));
  const canAdd = fields.length > 0 && draft.length < MAX_CONDITIONS;

  function handleOpenChange(next: boolean) {
    // Al abrir, el borrador parte de lo aplicado (la URL puede haber cambiado desde chips).
    if (next) setDraft(conditions.map((cond) => ({ ...cond })));
    setOpen(next);
  }

  function updateAt(index: number, patch: Partial<DraftCondition>) {
    setDraft((current) => current.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  }

  function handleFieldChange(index: number, key: string) {
    const field = fieldsByKey.get(key);
    if (!field) return;
    updateAt(index, { field: key, op: OPS_BY_TYPE[field.type][0], value: undefined });
  }

  function handleOpChange(index: number, nextOp: AdvancedFilterOp) {
    setDraft((current) =>
      current.map((item, i) => {
        if (i !== index) return item;
        // El valor solo se conserva si la forma sigue siendo la misma (p. ej. "Es" -> "No es").
        const keepValue = valueShapeOf(item.op) === valueShapeOf(nextOp);
        return { ...item, op: nextOp, value: keepValue ? item.value : undefined };
      }),
    );
  }

  function handleApply() {
    const next: AdvancedFilterCondition[] = [];
    for (const item of draft) {
      const field = fieldsByKey.get(item.field);
      if (!field) continue;
      const cond = normalizeRawCondition(field, item.op, item.value);
      if (cond) next.push(cond);
    }
    onChange(next.slice(0, MAX_CONDITIONS));
    setOpen(false);
  }

  return (
    <Popover open={open} onOpenChange={handleOpenChange}>
      <PopoverTrigger
        render={
          <AppButton
            type="button"
            variant="outline"
            size="md"
            className="bg-white"
            title="Filtro avanzado"
            aria-label={conditions.length > 0 ? `Filtro avanzado (${conditions.length})` : "Filtro avanzado"}
            leftIcon={<SlidersHorizontalIcon aria-hidden="true" />}
          />
        }
      >
        <span className="max-md:hidden md:max-xl:hidden">Filtro avanzado</span>
        {conditions.length > 0 ? (
          <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-xs text-white">
            {conditions.length}
          </span>
        ) : null}
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-[min(42rem,calc(100vw-2rem))] flex-col gap-4 p-4">
        <p className="text-xs text-muted-foreground">Se deben cumplir todas las condiciones</p>

        {draft.length === 0 ? (
          <p className="text-sm text-muted-foreground">Sin condiciones. Agrega una para filtrar.</p>
        ) : (
          <div className="flex max-h-[50vh] flex-col gap-3 overflow-y-auto">
            {draft.map((cond, index) => {
              const field = fieldsByKey.get(cond.field);
              if (!field) return null;
              const rowId = `${baseId}-${index}`;
              return (
                <div key={rowId} className="flex flex-col gap-2 rounded-xl border border-border p-3 sm:flex-row sm:items-start">
                  <SimpleSelect
                    id={`${rowId}-field`}
                    options={fields.map((item) => ({ value: item.key, label: item.label }))}
                    value={cond.field}
                    onChange={(next) => next && handleFieldChange(index, next)}
                    className="sm:w-40 sm:shrink-0"
                  />
                  <SimpleSelect
                    id={`${rowId}-op`}
                    options={OPS_BY_TYPE[field.type].map((op) => ({ value: op, label: OP_LABELS[op] }))}
                    value={cond.op}
                    onChange={(next) => next && handleOpChange(index, next)}
                    className="sm:w-40 sm:shrink-0"
                  />
                  <ValueEditor
                    id={rowId}
                    field={field}
                    cond={cond}
                    onValueChange={(value) => updateAt(index, { value })}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label="Quitar condición"
                    className="shrink-0"
                    onClick={() => setDraft((current) => current.filter((_, i) => i !== index))}
                  >
                    <XIcon aria-hidden="true" />
                  </Button>
                </div>
              );
            })}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
          <AppButton
            type="button"
            variant="outline"
            size="sm"
            disabled={!canAdd}
            leftIcon={<PlusIcon aria-hidden="true" />}
            onClick={() => {
              const first = fields[0];
              if (!first) return;
              setDraft((current) => [...current, { field: first.key, op: OPS_BY_TYPE[first.type][0] }]);
            }}
          >
            Agregar condición
          </AppButton>
          <div className="flex items-center gap-2">
            <AppButton type="button" variant="ghost" size="sm" onClick={() => setDraft([])}>
              Limpiar
            </AppButton>
            <AppButton type="button" size="sm" onClick={handleApply}>
              Aplicar
            </AppButton>
          </div>
        </div>
      </PopoverContent>
    </Popover>
  );
}
