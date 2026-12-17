"use client";

import { SlidersHorizontalIcon, XIcon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { fieldControlClass } from "@/shared/components/field-styles";
import { SimpleSelect } from "@/shared/components/simple-select";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/shared/components/ui/popover";
import { cn } from "@/shared/lib/utils";
import type { FilterDef } from "./types";
import type { FilterUpdate } from "./use-data-table-state";

/** Valor de un filtro: texto, lista de textos (multi-select) o ausente. */
export type FilterValue = string | string[] | undefined;

export interface FiltersPopoverProps {
  filters: FilterDef[];
  /** Valores activos por clave (vacío o lista vacía = sin filtro). */
  values: Record<string, FilterValue>;
  /** Etiquetas de los filtros async-select. */
  labels: Record<string, string>;
  onSetFilter: (key: string, value: FilterUpdate, label?: string) => void;
}

interface FilterControlProps {
  def: FilterDef;
  value: FilterValue;
  label: string | undefined;
  onSet: (value: FilterUpdate, label?: string) => void;
}

/** Hay filtro activo si tiene texto no vacío o una lista con elementos. */
function isActive(value: FilterValue): boolean {
  return Array.isArray(value) ? value.length > 0 : Boolean(value);
}

/** Texto del valor, o null si el filtro no es de texto (multi-select). */
function textOf(value: FilterValue): string | null {
  return typeof value === "string" ? value : null;
}

function FilterControl({ def, value, label, onSet }: FilterControlProps) {
  const id = `filter-${def.key}`;

  switch (def.type) {
    case "select":
      return (
        <FormField label={def.label} htmlFor={id}>
          <SimpleSelect
            id={id}
            options={def.options}
            value={textOf(value)}
            placeholder="Todos"
            clearable
            onChange={(next) => onSet(next ?? undefined, def.options.find((option) => option.value === next)?.label)}
          />
        </FormField>
      );
    case "multi-select": {
      const selected = Array.isArray(value) ? value : [];
      return (
        <div className="flex flex-col gap-2">
          <span className="text-sm font-medium text-foreground">{def.label}</span>
          <div role="group" aria-label={def.label} className="flex max-h-56 flex-col gap-2 overflow-y-auto">
            {def.options.map((option) => {
              const optionId = `${id}-${option.value}`;
              const checked = selected.includes(option.value);
              return (
                <div key={option.value} className="flex items-center gap-2">
                  <Checkbox
                    id={optionId}
                    checked={checked}
                    onCheckedChange={(next) =>
                      // Función: la lista actual se lee de la URL viva, no del `value` capturado en render.
                      onSet((current) =>
                        next
                          ? [...current.filter((item) => item !== option.value), option.value]
                          : current.filter((item) => item !== option.value),
                      )
                    }
                  />
                  <Label htmlFor={optionId} className="text-sm font-normal">
                    {option.label}
                  </Label>
                </div>
              );
            })}
          </div>
        </div>
      );
    }
    case "boolean":
      return (
        <FormField label={def.label} htmlFor={id}>
          <SimpleSelect
            id={id}
            options={[
              { value: "true", label: def.trueLabel },
              { value: "false", label: def.falseLabel },
            ]}
            value={textOf(value)}
            placeholder="Todos"
            clearable
            onChange={(next) => onSet(next ?? undefined, next === "true" ? def.trueLabel : def.falseLabel)}
          />
        </FormField>
      );
    case "date":
      return (
        <FormField label={def.label} htmlFor={id}>
          <Input
            id={id}
            type="date"
            value={textOf(value) ?? ""}
            className={fieldControlClass}
            onChange={(event) => onSet(event.currentTarget.value || undefined)}
          />
        </FormField>
      );
    case "async-select":
      return (
        <FormField label={def.label} htmlFor={id}>
          <AsyncSelect<unknown>
            id={id}
            value={textOf(value)}
            selectedLabel={label ?? null}
            fetcher={def.fetcher}
            getValue={(item) => String(def.getValue(item))}
            getLabel={def.getLabel}
            queryKey={def.queryKey}
            placeholder={def.placeholder ?? "Buscar…"}
            clearable
            onChange={(item) => {
              if (item === null) {
                onSet(undefined);
                return;
              }
              onSet(String(def.getValue(item)), def.getLabel(item));
            }}
          />
        </FormField>
      );
  }
}

/** Botón "Filtros" con contador de activos y un popover con un control por filtro. */
export function FiltersPopover({ filters, values, labels, onSetFilter }: FiltersPopoverProps) {
  const activeCount = filters.filter((def) => isActive(values[def.key])).length;

  return (
    <Popover>
      <PopoverTrigger
        render={
          <AppButton
            type="button"
            variant="outline"
            size="md"
            className="bg-white"
            title="Filtros"
            aria-label={activeCount > 0 ? `Filtros (${activeCount})` : "Filtros"}
            leftIcon={<SlidersHorizontalIcon aria-hidden="true" />}
          />
        }
      >
        <span className="max-md:hidden md:max-xl:hidden">Filtros</span>
        {activeCount > 0 ? (
          <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-xs text-white">
            {activeCount}
          </span>
        ) : null}
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-80 flex-col gap-4 p-4">
        {filters.map((def) => (
          <FilterControl
            key={def.key}
            def={def}
            value={values[def.key]}
            label={labels[def.key]}
            onSet={(value, label) => onSetFilter(def.key, value, label)}
          />
        ))}
      </PopoverContent>
    </Popover>
  );
}

/** Texto del chip: una opción se muestra con su etiqueta; varias, solo la cantidad. */
function displayValue(def: FilterDef, value: string | string[], label: string | undefined): string {
  if (Array.isArray(value)) {
    if (value.length === 1) {
      return (def.type === "multi-select" ? def.options.find((option) => option.value === value[0])?.label : undefined) ?? value[0];
    }
    return String(value.length);
  }
  switch (def.type) {
    case "select":
      return def.options.find((option) => option.value === value)?.label ?? value;
    case "multi-select":
      return def.options.find((option) => option.value === value)?.label ?? value;
    case "boolean":
      return value === "true" ? def.trueLabel : def.falseLabel;
    case "async-select":
      return label ?? value;
    case "date":
      return value;
  }
}

export interface ActiveFilterChipsProps {
  filters: FilterDef[];
  values: Record<string, FilterValue>;
  labels: Record<string, string>;
  onRemove: (key: string) => void;
  onClear: () => void;
}

/** Chips de los filtros activos, cada uno con botón para quitarlo, y "Limpiar filtros". */
export function ActiveFilterChips({ filters, values, labels, onRemove, onClear }: ActiveFilterChipsProps) {
  const active = filters.filter((def) => isActive(values[def.key]));
  if (active.length === 0) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 px-4 pb-3">
      {active.map((def) => (
        <span
          key={def.key}
          className={cn(
            "inline-flex items-center gap-1 rounded-full border border-border bg-muted/60 py-1 pr-1 pl-3 text-xs text-foreground",
          )}
        >
          <span className="text-muted-foreground">{def.label}:</span>
          <span className="font-medium">{displayValue(def, values[def.key] ?? "", labels[def.key])}</span>
          <button
            type="button"
            aria-label={`Quitar filtro ${def.label}`}
            onClick={() => onRemove(def.key)}
            className="flex size-5 items-center justify-center rounded-full hover:bg-background"
          >
            <XIcon className="size-3" aria-hidden="true" />
          </button>
        </span>
      ))}
      <AppButton type="button" variant="ghost" size="sm" onClick={onClear}>
        Limpiar filtros
      </AppButton>
    </div>
  );
}
