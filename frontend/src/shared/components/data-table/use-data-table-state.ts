import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef } from "react";
import type { DataTableQueryParams } from "./types";

export const PAGE_SIZES = [10, 25, 50, 100] as const;
export type PageSize = (typeof PAGE_SIZES)[number];
export const DEFAULT_PAGE_SIZE: PageSize = 25;

const MIN_SEARCH_CHARS = 3;

export interface DataTableUrlState {
  search: string;
  page: number;
  size: PageSize;
  sort: string | undefined;
  /** Valor por clave: texto, o lista de textos para los filtros multi-select. */
  filters: Record<string, string | string[]>;
  filterLabels: Record<string, string>;
}

export interface UseDataTableStateOptions {
  /** Claves de filtro que se leen de la URL. */
  filterKeys: readonly string[];
  /** Subconjunto de filterKeys que son multi-select (parámetros repetidos en la URL). */
  multiKeys?: readonly string[];
  /** Prefijo de los parámetros (p. ej. "g_") para que dos tablas no choquen. */
  urlPrefix?: string;
  /** Tamaño de página inicial cuando la URL no lo indica. Por defecto DEFAULT_PAGE_SIZE. */
  defaultPageSize?: PageSize;
}

/**
 * Valor nuevo de un filtro. Para multi-select también puede pasarse una función que recibe
 * la lista actual (leída de la URL viva, no del render) y devuelve la nueva lista.
 */
export type FilterUpdate = string | string[] | undefined | ((current: string[]) => string[]);

export interface UseDataTableStateResult {
  state: DataTableUrlState;
  setSearch: (value: string) => void;
  setPage: (page: number) => void;
  setSize: (size: PageSize) => void;
  setSort: (sort: string | undefined) => void;
  /** Guarda o quita un filtro. `label` se guarda para mostrarlo en chips (async-select). Lista vacía = quitar. */
  setFilter: (key: string, value: FilterUpdate, label?: string) => void;
  clearFilters: () => void;
  queryParams: DataTableQueryParams;
}

function isPageSize(value: number): value is PageSize {
  return PAGE_SIZES.some((size) => size === value);
}

function parsePage(raw: string | null): number {
  const parsed = Number(raw);
  return Number.isInteger(parsed) && parsed >= 1 ? parsed : 1;
}

function parseSize(raw: string | null, defaultSize: PageSize): PageSize {
  const parsed = Number(raw);
  return isPageSize(parsed) ? parsed : defaultSize;
}

function prefixed(prefix: string, name: string): string {
  return `${prefix}${name}`;
}

function setOrDelete(params: URLSearchParams, name: string, value: string | undefined): void {
  if (value === undefined || value === "") {
    params.delete(name);
  } else {
    params.set(name, value);
  }
}

/** Reemplaza todos los valores de una clave por la lista (vacía = quitar la clave). */
function setAll(params: URLSearchParams, name: string, values: readonly string[]): void {
  params.delete(name);
  for (const value of values) {
    if (value !== "") {
      params.append(name, value);
    }
  }
}

/**
 * Estado de la tabla en la URL (search, page, size, sort, filtros).
 * Cambiar búsqueda, filtros, tamaño u orden reinicia la página a 1.
 */
export function useDataTableState({
  filterKeys,
  multiKeys = [],
  urlPrefix = "",
  defaultPageSize = DEFAULT_PAGE_SIZE,
}: UseDataTableStateOptions): UseDataTableStateResult {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const rawSearch = searchParams.get(prefixed(urlPrefix, "search")) ?? "";
  const page = parsePage(searchParams.get(prefixed(urlPrefix, "page")));
  const size = parseSize(searchParams.get(prefixed(urlPrefix, "size")), defaultPageSize);
  const sort = searchParams.get(prefixed(urlPrefix, "sort")) || undefined;

  const filters: Record<string, string | string[]> = {};
  const filterLabels: Record<string, string> = {};
  for (const key of filterKeys) {
    if (multiKeys.includes(key)) {
      const values = searchParams.getAll(prefixed(urlPrefix, key)).filter((item) => item !== "");
      if (values.length > 0) {
        filters[key] = values;
      }
      continue;
    }
    const value = searchParams.get(prefixed(urlPrefix, key));
    if (value) {
      filters[key] = value;
      const label = searchParams.get(prefixed(urlPrefix, `${key}_label`));
      if (label) {
        filterLabels[key] = label;
      }
    }
  }

  // Query encolada por un router.replace aún no reflejado en searchParams (evita perder clics seguidos).
  const pendingQueryRef = useRef<string | null>(null);

  useEffect(() => {
    pendingQueryRef.current = null;
  }, [searchParams]);

  const update = useCallback(
    (mutate: (params: URLSearchParams) => void) => {
      const next = new URLSearchParams(pendingQueryRef.current ?? searchParams.toString());
      mutate(next);
      const query = next.toString();
      pendingQueryRef.current = query;
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  const setSearch = useCallback(
    (value: string) =>
      update((params) => {
        setOrDelete(params, prefixed(urlPrefix, "search"), value);
        params.delete(prefixed(urlPrefix, "page"));
      }),
    [update, urlPrefix],
  );

  const setPage = useCallback(
    (nextPage: number) =>
      update((params) => {
        setOrDelete(params, prefixed(urlPrefix, "page"), nextPage <= 1 ? undefined : String(nextPage));
      }),
    [update, urlPrefix],
  );

  const setSize = useCallback(
    (nextSize: PageSize) =>
      update((params) => {
        setOrDelete(params, prefixed(urlPrefix, "size"), nextSize === defaultPageSize ? undefined : String(nextSize));
        params.delete(prefixed(urlPrefix, "page"));
      }),
    [update, urlPrefix, defaultPageSize],
  );

  const setSort = useCallback(
    (nextSort: string | undefined) =>
      update((params) => {
        setOrDelete(params, prefixed(urlPrefix, "sort"), nextSort);
        params.delete(prefixed(urlPrefix, "page"));
      }),
    [update, urlPrefix],
  );

  const setFilter = useCallback(
    (key: string, value: FilterUpdate, label?: string) =>
      update((params) => {
        if (typeof value === "function") {
          const name = prefixed(urlPrefix, key);
          const current = params.getAll(name).filter((item) => item !== "");
          setAll(params, name, value(current));
          params.delete(prefixed(urlPrefix, `${key}_label`));
        } else if (Array.isArray(value)) {
          setAll(params, prefixed(urlPrefix, key), value);
          params.delete(prefixed(urlPrefix, `${key}_label`));
        } else {
          setOrDelete(params, prefixed(urlPrefix, key), value);
          setOrDelete(params, prefixed(urlPrefix, `${key}_label`), value === undefined ? undefined : label);
        }
        params.delete(prefixed(urlPrefix, "page"));
      }),
    [update, urlPrefix],
  );

  const filterKeysSignature = filterKeys.join("|");
  const clearFilters = useCallback(
    () =>
      update((params) => {
        for (const key of filterKeysSignature.split("|").filter(Boolean)) {
          params.delete(prefixed(urlPrefix, key));
          params.delete(prefixed(urlPrefix, `${key}_label`));
        }
        params.delete(prefixed(urlPrefix, "page"));
      }),
    [update, urlPrefix, filterKeysSignature],
  );

  const trimmedSearch = rawSearch.trim();
  // Los filtros multi-select van como string[]; DataTableQueryParams no lo declara (ver types.ts).
  const queryParams = {
    ...(trimmedSearch.length >= MIN_SEARCH_CHARS ? { search: trimmedSearch } : {}),
    page,
    size,
    sort,
    ...filters,
  } as DataTableQueryParams;

  return {
    state: { search: rawSearch, page, size, sort, filters, filterLabels },
    setSearch,
    setPage,
    setSize,
    setSort,
    setFilter,
    clearFilters,
    queryParams,
  };
}
