import type { RowData } from "@tanstack/table-core";

declare module "@tanstack/table-core" {
  interface ColumnMeta<TData extends RowData, TValue> {
    /** Celda del body en formato oración (sin MAYÚSCULAS), p. ej. etiquetas de sistema. */
    normalCase?: boolean;
  }
}
