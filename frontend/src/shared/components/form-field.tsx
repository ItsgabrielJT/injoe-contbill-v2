import type { ReactNode } from "react";
import { Label } from "@/shared/components/ui/label";
import { cn } from "@/shared/lib/utils";

export interface FormFieldProps {
  label: string;
  /** Id del control asociado; también base de los ids de error y hint. */
  htmlFor: string;
  required?: boolean;
  hint?: string;
  error?: string;
  children: ReactNode;
  className?: string;
}

/** Id del mensaje de error de un campo (`${htmlFor}-error`). */
export function errorId(htmlFor: string): string {
  return `${htmlFor}-error`;
}

/** Id del texto de ayuda de un campo (`${htmlFor}-hint`). */
export function hintId(htmlFor: string): string {
  return `${htmlFor}-hint`;
}

/** Contenedor de campo: etiqueta (con * si es obligatorio), control, error o ayuda. */
export function FormField({ label, htmlFor, required, hint, error, children, className }: FormFieldProps) {
  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <Label htmlFor={htmlFor} className="text-sm font-medium text-foreground uppercase">
        {label}
        {required ? (
          <span className="ml-0.5 text-destructive" aria-hidden="true">
            *
          </span>
        ) : null}
      </Label>
      {children}
      {error ? (
        <p id={errorId(htmlFor)} className="text-xs text-destructive uppercase">
          {error}
        </p>
      ) : hint ? (
        <p id={hintId(htmlFor)} className="text-xs text-muted-foreground uppercase">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
