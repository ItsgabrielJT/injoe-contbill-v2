import type { AdvancedFilterCondition, AdvancedFilterOp, AdvancedFilterType } from "./types";

/** Operadores permitidos por tipo de campo. El primero es el predeterminado al agregar una condición. */
export const OPS_BY_TYPE: Record<AdvancedFilterType, readonly AdvancedFilterOp[]> = {
  text: ["contains", "not_contains", "eq", "starts_with", "ends_with", "empty", "not_empty"],
  number: ["eq", "ne", "gt", "gte", "lt", "lte", "between", "empty", "not_empty"],
  date: ["eq", "before", "after", "between", "empty", "not_empty"],
  enum: ["is", "is_not", "in", "empty", "not_empty"],
};

export const OP_LABELS: Record<AdvancedFilterOp, string> = {
  contains: "Contiene",
  not_contains: "No contiene",
  eq: "Igual a",
  ne: "Distinto de",
  starts_with: "Empieza con",
  ends_with: "Termina con",
  gt: "Mayor que",
  gte: "Mayor o igual",
  lt: "Menor que",
  lte: "Menor o igual",
  between: "Entre",
  before: "Antes de",
  after: "Después de",
  is: "Es",
  is_not: "No es",
  in: "Es uno de",
  empty: "Vacío",
  not_empty: "No vacío",
};

/** Forma del valor que pide el operador: ninguno, uno, par (between) o lista (in). */
export type ValueShape = "none" | "single" | "pair" | "list";

export function valueShapeOf(op: AdvancedFilterOp): ValueShape {
  switch (op) {
    case "empty":
    case "not_empty":
      return "none";
    case "between":
      return "pair";
    case "in":
      return "list";
    default:
      return "single";
  }
}

/** Indica si el operador necesita un valor (todos menos "empty" y "not_empty"). */
export function opNeedsValue(op: AdvancedFilterOp): boolean {
  return valueShapeOf(op) !== "none";
}

function isPresent(value: unknown): boolean {
  if (typeof value === "number") return Number.isFinite(value);
  if (typeof value === "string") return value.trim() !== "";
  return false;
}

/** Condición completa: los operadores sin valor siempre lo son; los demás exigen valor(es) no vacío(s). */
export function isConditionComplete(cond: AdvancedFilterCondition): boolean {
  if (!opNeedsValue(cond.op)) return true;
  const { value } = cond;
  switch (valueShapeOf(cond.op)) {
    case "pair":
      return Array.isArray(value) && value.length === 2 && value.every(isPresent);
    case "list":
      return Array.isArray(value) && value.length > 0 && value.every(isPresent);
    default:
      return isPresent(value);
  }
}
