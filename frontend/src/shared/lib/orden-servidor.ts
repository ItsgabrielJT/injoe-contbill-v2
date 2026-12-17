/*
 * Traduce el orden de una tabla MUI (sortModel) al parámetro `sort` del backend ("campo" o "-campo").
 * El mapa lleva el campo de la columna MUI al campo de la lista blanca del backend. Campos sin mapa = sin orden.
 */

export interface OrdenColumna {
  field: string;
  sort?: "asc" | "desc" | null;
}

export function ordenServidor(modelo: readonly OrdenColumna[], mapa: Readonly<Record<string, string>>): string | undefined {
  const [primero] = modelo;
  const campo = primero ? mapa[primero.field] : undefined;
  if (!primero || !campo) return undefined;
  return `${primero.sort === "desc" ? "-" : ""}${campo}`;
}
