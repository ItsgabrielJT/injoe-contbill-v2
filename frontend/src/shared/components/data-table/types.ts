import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import type { RowData } from "@tanstack/react-table";
import type { ReactNode } from "react";

/** Metadatos de columna: etiqueta para menús y export, y reglas de visibilidad. */
export interface DataTableColumnMeta {
  label: string;
  /** Celda del pie de la tabla (fila de totales). Recibe el `summary` de la página actual. */
  footer?: (summary: Record<string, number> | undefined) => ReactNode;
  /** Clave que recibe el backend en `columns` (por defecto, el id de la columna). */
  exportKey?: string;
  /** Si la columna puede ocultarse desde el menú. Por defecto true. */
  hideable?: boolean;
  /** Si la columna arranca oculta (solo aplica si el usuario no ha guardado preferencias). */
  defaultHidden?: boolean;
  /** Si la columna se envía al export. Por defecto true; false para columnas de acciones. */
  exportable?: boolean;
  /** Celda en formato oración (sin MAYÚSCULAS), para columnas con etiquetas de sistema. */
  normalCase?: boolean;
}

/** Columna de la tabla: definición de TanStack (API v8 de compatibilidad) + id y meta obligatorios. */
export type DataTableColumn<T extends RowData> = LegacyColumnDef<T> & {
  id: string;
  meta: DataTableColumnMeta;
};

/** Respuesta paginada que devuelve el fetcher de cada módulo. */
export interface PageResult<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  /** Totales de todo el conjunto filtrado (no de la página). Lo lee `meta.footer`. */
  summary?: Record<string, number>;
}

/**
 * Valor de un parámetro de consulta que viaja solo al export (listas como parámetros repetidos).
 * Se usa en `exportParams` de DataTable; el índice de DataTableQueryParams no cambia.
 */
export type DataTableParamValue = string | number | string[] | number[] | undefined;

/** Parámetros que recibe el fetcher. `search` solo llega con 3 o más caracteres. */
export interface DataTableQueryParams {
  search?: string;
  page: number;
  size: number;
  /** "campo" ascendente o "-campo" descendente. */
  sort?: string;
  /** Condiciones del Filtro avanzado serializadas como JSON (solo si la tabla lo declara). */
  filters?: string;
  /**
   * Los filtros multi-select llegan como string[] (ver MultiSelectFilterDef). El índice no lo declara
   * para no cambiar el tipo que usan los módulos existentes; solo los módulos con multi-select lo leen como lista.
   */
  [filterKey: string]: string | number | undefined;
}

export interface FilterOption {
  value: string;
  label: string;
}

export interface SelectFilterDef {
  type: "select";
  key: string;
  label: string;
  options: FilterOption[];
}

/** Filtro con búsqueda remota. TItem se fija en el módulo (método syntax para variancia). */
export interface AsyncSelectFilterDef<TItem = unknown> {
  type: "async-select";
  key: string;
  label: string;
  fetcher(search: string): Promise<TItem[]>;
  getValue(item: TItem): string | number;
  getLabel(item: TItem): string;
  queryKey: readonly unknown[];
  placeholder?: string;
}

export interface BooleanFilterDef {
  type: "boolean";
  key: string;
  label: string;
  trueLabel: string;
  falseLabel: string;
}

/** Filtro de fecha (input type=date). El valor se envía como texto YYYY-MM-DD. */
export interface DateFilterDef {
  type: "date";
  key: string;
  label: string;
}

/** Filtro de selección múltiple con opciones fijas. El valor es una lista de valores (se envía como parámetros repetidos). */
export interface MultiSelectFilterDef {
  type: "multi-select";
  key: string;
  label: string;
  options: FilterOption[];
}

export type FilterDef = SelectFilterDef | AsyncSelectFilterDef | BooleanFilterDef | DateFilterDef | MultiSelectFilterDef;
