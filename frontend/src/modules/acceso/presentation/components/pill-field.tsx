import type { ReactNode } from "react";

/** Estilo pill de los inputs de acceso (h-14, borde 1.5px, foco con anillo primary-soft). */
export const PILL_INPUT_CLASS =
  "h-14 rounded-full border-[1.5px] border-border bg-card-2 px-[22px] text-[15px] text-foreground shadow-none transition-[border-color,box-shadow,background-color] duration-200 placeholder:text-[#a9adb3] focus-visible:border-primary focus-visible:bg-card focus-visible:ring-4 focus-visible:ring-primary-soft aria-invalid:border-destructive aria-invalid:ring-destructive/10 md:text-[15px]";

interface PillFieldProps {
  id: string;
  label: string;
  error?: string | null;
  /** Acción junto al campo (p. ej. enlace "¿Olvidaste tu contraseña?"). Va sobre el borde a la derecha en escritorio y debajo en móvil. */
  action?: ReactNode;
  /** Input del campo: debe usar PILL_INPUT_CLASS y el id indicado. */
  children: ReactNode;
}

/** Campo con label flotante sobre el borde superior del pill y mensaje de error debajo. */
export function PillField({ id, label, error, action, children }: PillFieldProps) {
  return (
    <div className="relative flex flex-col">
      {children}
      <label
        htmlFor={id}
        className="absolute -top-[9px] left-5 z-10 bg-card px-1.5 text-[13px] leading-[18px] font-medium text-foreground"
      >
        {label}
      </label>
      {action ? (
        <div className="mt-2 flex justify-end min-[900px]:absolute min-[900px]:-top-[9px] min-[900px]:right-5 min-[900px]:z-10 min-[900px]:mt-0 min-[900px]:bg-card min-[900px]:px-1.5">
          {action}
        </div>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 ml-5 text-xs leading-snug text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
