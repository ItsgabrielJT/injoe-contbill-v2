"use client";

import { forwardRef, useRef, type ChangeEvent, type FocusEvent, type MouseEvent } from "react";
import { Input } from "@/shared/components/ui/input";
import { agruparMiles } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";
import { fieldControlClass } from "./field-styles";

const DECIMAL_DIGITS = 2;

export interface MoneyInputProps {
  /** Valor canónico como texto (punto decimal, sin comas). Cadena vacía = sin valor (nunca se muestra 0 por defecto). */
  value: string;
  onChange: (value: string) => void;
  onBlur?: (event: FocusEvent<HTMLInputElement>) => void;
  id?: string;
  name?: string;
  disabled?: boolean;
  placeholder?: string;
  /** Permite un signo menos al inicio. */
  allowNegative?: boolean;
  /** Máximo de decimales aceptados y mostrados al salir del campo. Por defecto 2. */
  decimales?: number;
  ariaInvalid?: boolean;
  className?: string;
}

/** Deja solo dígitos y un punto decimal; las comas de miles se descartan, máximo `decimales` decimales. */
function sanitizeMoney(raw: string, allowNegative: boolean, decimales: number): string {
  const withDot = raw.replace(/,/g, "");
  const negative = allowNegative && withDot.startsWith("-");
  const digitsAndDots = withDot.replace(/[^0-9.]/g, "");
  const dotIndex = digitsAndDots.indexOf(".");

  let body = digitsAndDots;
  if (dotIndex !== -1) {
    const integerPart = digitsAndDots.slice(0, dotIndex).replace(/\./g, "");
    const decimalPart = digitsAndDots
      .slice(dotIndex + 1)
      .replace(/\./g, "")
      .slice(0, decimales);
    body = `${integerPart}.${decimalPart}`;
  }

  return negative ? `-${body}` : body;
}

/** Normaliza a `decimales` al salir del campo. Vacío o sin dígitos = "". */
function normalizeMoney(value: string, decimales: number): string {
  const negative = value.startsWith("-");
  const body = negative ? value.slice(1) : value;
  const [integerPart = "", decimalPart = ""] = body.split(".");

  if (integerPart === "" && decimalPart === "") {
    return "";
  }

  const integer = integerPart === "" ? "0" : integerPart.replace(/^0+(?=\d)/, "");
  const decimals = (decimalPart + "0".repeat(decimales)).slice(0, decimales);
  return `${negative ? "-" : ""}${integer}.${decimals}`;
}

/**
 * Campo de monto. Al entrar selecciona todo el texto; al salir normaliza a 2 decimales.
 * Compatible con react-hook-form (Controller) gracias al ref reenviado.
 */
export const MoneyInput = forwardRef<HTMLInputElement, MoneyInputProps>(function MoneyInput(
  {
    value,
    onChange,
    onBlur,
    id,
    name,
    disabled,
    placeholder = "0.00",
    allowNegative = false,
    decimales = DECIMAL_DIGITS,
    ariaInvalid,
    className,
  },
  ref,
) {
  // Solo en el primer foco se evita que el click (mouseup) deseleccione el texto (Safari).
  const justFocusedRef = useRef(false);

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    onChange(sanitizeMoney(event.target.value, allowNegative, decimales));
  }

  function handleFocus(event: FocusEvent<HTMLInputElement>) {
    justFocusedRef.current = true;
    event.currentTarget.select();
  }

  function handleMouseUp(event: MouseEvent<HTMLInputElement>) {
    if (justFocusedRef.current) {
      event.preventDefault();
      justFocusedRef.current = false;
    }
  }

  function handleBlur(event: FocusEvent<HTMLInputElement>) {
    justFocusedRef.current = false;
    const normalized = normalizeMoney(value, decimales);
    if (normalized !== value) {
      onChange(normalized);
    }
    onBlur?.(event);
  }

  return (
    <Input
      ref={ref}
      id={id}
      name={name}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      value={agruparMiles(value)}
      placeholder={placeholder}
      disabled={disabled}
      aria-invalid={ariaInvalid || undefined}
      className={cn(fieldControlClass, "text-right tabular-nums", className)}
      onChange={handleChange}
      onFocus={handleFocus}
      onMouseUp={handleMouseUp}
      onBlur={handleBlur}
    />
  );
});
