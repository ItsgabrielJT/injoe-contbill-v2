import { OPS_BY_TYPE, isConditionComplete, valueShapeOf } from "./operators";
import type { AdvancedFilterCondition, AdvancedFilterField, AdvancedFilterOp } from "./types";

/** Máximo de condiciones aceptadas (igual que el backend). */
export const MAX_CONDITIONS = 20;

type Scalar = string | number;

/** Normaliza un escalar según el tipo del campo. Devuelve undefined si no es válido o está vacío. */
function normalizeScalar(raw: unknown, type: AdvancedFilterField["type"]): Scalar | undefined {
  if (type === "number") {
    const parsed = typeof raw === "number" ? raw : typeof raw === "string" && raw.trim() !== "" ? Number(raw) : NaN;
    return Number.isFinite(parsed) ? parsed : undefined;
  }
  if (typeof raw === "number") return Number.isFinite(raw) ? String(raw) : undefined;
  if (typeof raw !== "string") return undefined;
  const trimmed = raw.trim();
  if (trimmed === "") return undefined;
  return type === "text" ? trimmed.toUpperCase() : trimmed;
}

/**
 * Valida y normaliza una condición cruda (de la URL o del borrador de la UI) contra su campo.
 * Devuelve undefined si el operador no pertenece al tipo del campo o el valor no encaja.
 */
export function normalizeRawCondition(
  field: AdvancedFilterField,
  rawOp: unknown,
  rawValue: unknown,
): AdvancedFilterCondition | undefined {
  if (typeof rawOp !== "string" || !(OPS_BY_TYPE[field.type] as readonly string[]).includes(rawOp)) return undefined;
  const op = rawOp as AdvancedFilterOp;
  const shape = valueShapeOf(op);

  if (shape === "none") return { field: field.key, op };

  let value: Scalar | Scalar[] | undefined;
  if (shape === "single") {
    value = normalizeScalar(rawValue, field.type);
  } else {
    if (!Array.isArray(rawValue)) return undefined;
    const items = rawValue.map((item) => normalizeScalar(item, field.type));
    if (items.some((item) => item === undefined)) return undefined;
    if (shape === "pair" && items.length !== 2) return undefined;
    if (shape === "list" && items.length === 0) return undefined;
    value = items as Scalar[];
  }

  if (value === undefined) return undefined;
  const cond: AdvancedFilterCondition = { field: field.key, op, value };
  return isConditionComplete(cond) ? cond : undefined;
}

/**
 * Serializa las condiciones completas como JSON para la URL y el backend.
 * Devuelve undefined si no hay ninguna condición completa.
 */
export function serializeConditions(conds: readonly AdvancedFilterCondition[]): string | undefined {
  const complete = conds.filter(isConditionComplete);
  if (complete.length === 0) return undefined;
  return JSON.stringify(complete);
}

/**
 * Lee el JSON de la URL. Descarta todo lo que no sea válido: JSON roto, campos desconocidos,
 * operadores que no corresponden al tipo del campo o valores incompletos. Máximo 20 condiciones.
 */
export function parseConditions(raw: string | null | undefined, fields: readonly AdvancedFilterField[]): AdvancedFilterCondition[] {
  if (!raw) return [];

  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(data)) return [];

  const fieldsByKey = new Map(fields.map((field) => [field.key, field]));
  const result: AdvancedFilterCondition[] = [];

  for (const item of data) {
    if (result.length >= MAX_CONDITIONS) break;
    if (typeof item !== "object" || item === null) continue;
    const { field: fieldKey, op, value } = item as Record<string, unknown>;
    if (typeof fieldKey !== "string") continue;
    const field = fieldsByKey.get(fieldKey);
    if (!field) continue;
    const cond = normalizeRawCondition(field, op, value);
    if (cond) result.push(cond);
  }

  return result;
}
