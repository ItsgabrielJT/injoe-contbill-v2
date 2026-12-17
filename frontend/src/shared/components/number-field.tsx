import { forwardRef } from "react";
import { TextField, type TextFieldProps } from "./text-field";

/** Campo numérico (type=number). Usa min, max y step como props nativas del input. */
export type NumberFieldProps = Omit<TextFieldProps, "type">;

export const NumberField = forwardRef<HTMLInputElement, NumberFieldProps>(function NumberField(props, ref) {
  return <TextField ref={ref} type="number" {...props} />;
});
