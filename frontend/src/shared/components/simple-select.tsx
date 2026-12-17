"use client";

import { XIcon } from "lucide-react";
import { Button } from "@/shared/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/shared/components/ui/select";
import { cn } from "@/shared/lib/utils";
import { fieldControlClass } from "./field-styles";

export interface SimpleSelectOption<T extends string | number> {
  value: T;
  label: string;
  disabled?: boolean;
  /** Opcional: si se indica, la opción se muestra como chip de ese tono (.chip--{tono}) en la lista. */
  tone?: "neutral" | "info" | "success" | "warning" | "danger";
}

export interface SimpleSelectProps<T extends string | number> {
  /** Opciones fijas (catálogos quemados). */
  options: SimpleSelectOption<T>[];
  value: T | null;
  onChange: (value: T | null) => void;
  placeholder?: string;
  disabled?: boolean;
  /** Muestra un botón para quitar la selección. */
  clearable?: boolean;
  id?: string;
  ariaInvalid?: boolean;
  className?: string;
}

/** Select de opciones fijas sobre ui/select. */
export function SimpleSelect<T extends string | number>({
  options,
  value,
  onChange,
  placeholder = "Seleccionar",
  disabled = false,
  clearable = false,
  id,
  ariaInvalid,
  className,
}: SimpleSelectProps<T>) {
  const items = options.map((option) => ({ value: option.value, label: option.label }));

  return (
    <div className={cn("flex w-full items-center gap-1", className)}>
      <Select
        items={items}
        value={value}
        onValueChange={(next) => onChange(next)}
        disabled={disabled}
      >
        <SelectTrigger
          id={id}
          aria-invalid={ariaInvalid || undefined}
          className={cn(fieldControlClass, "data-[size=default]:h-10 flex-1")}
        >
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent>
          {options.map((option) => (
            <SelectItem key={String(option.value)} value={option.value} disabled={option.disabled}>
              {option.tone ? <span className={`chip chip--${option.tone}`}>{option.label}</span> : option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {clearable && value !== null ? (
        <Button className="uppercase"
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Limpiar selección"
          disabled={disabled}
          onClick={() => onChange(null)}
        >
          <XIcon aria-hidden="true" />
        </Button>
      ) : null}
    </div>
  );
}
