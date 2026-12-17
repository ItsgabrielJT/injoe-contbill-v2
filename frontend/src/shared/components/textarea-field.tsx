import { forwardRef, type ChangeEvent, type ComponentProps } from "react";
import { Textarea } from "@/shared/components/ui/textarea";
import { toUpperInputValue } from "@/shared/lib/text";
import { cn } from "@/shared/lib/utils";
import { FormField, errorId, hintId } from "./form-field";
import { fieldControlClass } from "./field-styles";

const NON_UPPERCASE_INPUT_MODES = new Set(["numeric", "decimal", "tel", "email", "url"]);

/** Por defecto MAYÚSCULAS salvo inputMode no textual; `uppercase` explícito siempre gana. */
function resolveUppercase(uppercase: boolean | undefined, inputMode: string | undefined): boolean {
  if (uppercase !== undefined) {
    return uppercase;
  }
  return !NON_UPPERCASE_INPUT_MODES.has(inputMode ?? "");
}

/** Área de texto con etiqueta, ayuda y error. Compatible con `register` de react-hook-form. */
export type TextareaFieldProps = Omit<ComponentProps<"textarea">, "id" | "ref"> & {
  id: string;
  label: string;
  required?: boolean;
  hint?: string;
  error?: string;
  containerClassName?: string;
  /** Transforma el texto a MAYÚSCULAS al escribir. Por defecto true salvo inputMode no textual. */
  uppercase?: boolean;
};

export const TextareaField = forwardRef<HTMLTextAreaElement, TextareaFieldProps>(function TextareaField(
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
    ...textareaProps
  },
  ref,
) {
  const uppercase = resolveUppercase(uppercaseProp, textareaProps.inputMode);
  const describedBy =
    [ariaDescribedBy, error ? errorId(id) : hint ? hintId(id) : undefined].filter(Boolean).join(" ") || undefined;

  function handleChange(event: ChangeEvent<HTMLTextAreaElement>) {
    if (uppercase) {
      toUpperInputValue(event.currentTarget);
    }
    onChange?.(event);
  }

  return (
    <FormField label={label} htmlFor={id} required={required} hint={hint} error={error} className={containerClassName}>
      <Textarea
        ref={ref}
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        aria-required={required || undefined}
        className={cn(fieldControlClass, "h-auto min-h-20 py-2", uppercase && "uppercase placeholder:normal-case", className)}
        {...textareaProps}
        onChange={handleChange}
      />
    </FormField>
  );
});
