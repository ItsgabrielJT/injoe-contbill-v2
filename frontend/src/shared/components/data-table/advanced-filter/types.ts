import type { AdvancedFilterTone } from "./tone";

/** Tipo de dato de un campo del filtro avanzado. Define los operadores y el control de valor. */
export type AdvancedFilterType = "text" | "number" | "date" | "enum";

export type AdvancedFilterOp =
  | "contains"
  | "not_contains"
  | "eq"
  | "ne"
  | "starts_with"
  | "ends_with"
  | "gt"
  | "gte"
  | "lt"
  | "lte"
  | "between"
  | "before"
  | "after"
  | "is"
  | "is_not"
  | "in"
  | "empty"
  | "not_empty";

export interface AdvancedFilterOption {
  value: string;
  label: string;
  /** Opcional: color del chip de la opción (y del chip del filtro aplicado). Sin tono = apariencia neutral. */
  tone?: AdvancedFilterTone;
}

/** Campo filtrable. `key` debe coincidir con la lista blanca del backend. */
export interface AdvancedFilterField {
  key: string;
  label: string;
  type: AdvancedFilterType;
  /** Opciones fijas; requeridas para el tipo "enum". */
  options?: AdvancedFilterOption[];
}

/** Condición: campo + operador + valor. Las condiciones se combinan con AND. */
export interface AdvancedFilterCondition {
  field: string;
  op: AdvancedFilterOp;
  /** Texto o número; lista para "between" (2 valores) e "in" (1 o más). Ausente en "empty" y "not_empty". */
  value?: string | number | (string | number)[];
}

export interface AdvancedFilterConfig {
  fields: AdvancedFilterField[];
}
