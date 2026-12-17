import { forwardRef, type ChangeEvent, type ComponentProps } from "react";
import { Input } from "@/shared/components/ui/input";
import { toUpperInputValue } from "@/shared/lib/text";
import { cn } from "@/shared/lib/utils";
import { FormField, errorId, hintId } from "./form-field";
import { fieldControlClass } from "./field-styles";

const NON_UPPERCASE_TYPES = new Set([
  "email", "password", "url", "tel", "number", "date", "datetime-local", "time", "search", "file", "hidden", "color",
]);
const NON_UPPERCASE_INPUT_MODES = new Set(["numeric", "decimal", "tel", "email", "url"]);

/** Por defecto MAYÚSCULAS salvo tipos/inputMode no textuales; `uppercase` explícito siempre gana. */
function resolveUppercase(uppercase: boolean | undefined, type: string | undefined, inputMode: string | undefined): boolean {
  if (uppercase !== undefined) {
    return uppercase;
  }
  return !NON_UPPERCASE_TYPES.has(type ?? "text") && !NON_UPPERCASE_INPUT_MODES.has(inputMode ?? "");
}

/** Campo de texto con etiqueta, ayuda y error. Compatible con `register` de react-hook-form. */
export type TextFieldProps = Omit<ComponentProps<"input">, "id" | "ref"> & {
  id: string;
  label: string;
  required?: boolean;
  hint?: string;
  error?: string;
  containerClassName?: string;
  /** Transforma el texto a MAYÚSCULAS al escribir. Por defecto true salvo type/inputMode no textuales. */
  uppercase?: boolean;
};

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(function TextField(
  {
    id,
    label,
    required,
    hint,
    error,
    className,
    containerClassName,
    uppercase: uppercaseProp,
    onChange,
    "aria-describedby": ariaDescribedBy,
    ...inputProps
  },
  ref,
) {
  const uppercase = resolveUppercase(uppercaseProp, inputProps.type, inputProps.inputMode);
  const describedBy =
    [ariaDescribedBy, error ? errorId(id) : hint ? hintId(id) : undefined].filter(Boolean).join(" ") || undefined;

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    if (uppercase) {
      toUpperInputValue(event.currentTarget);
    }
    onChange?.(event);
  }

  return (
    <FormField label={label} htmlFor={id} required={required} hint={hint} error={error} className={containerClassName}>
      <Input
        ref={ref}
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        aria-required={required || undefined}
        className={cn(fieldControlClass, uppercase && "uppercase placeholder:normal-case", className)}
        {...inputProps}
        onChange={handleChange}
      />
    </FormField>
  );
});
