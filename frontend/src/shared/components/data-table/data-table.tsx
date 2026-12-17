"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { flexRender, type RowData, type SortingState, type Updater } from "@tanstack/react-table";
import { useLegacyTable } from "@tanstack/react-table/legacy";
import { AlertCircleIcon, ArrowDownIcon, ArrowUpDownIcon, ArrowUpIcon, InboxIcon } from "lucide-react";
import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { EmptyState } from "@/shared/components/empty-state";
import { ExportButtons } from "@/shared/components/export-buttons";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import {
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/shared/components/ui/table";
import { TableScrollArea } from "@/shared/components/ui/table-scroll-area";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { usePermissions } from "@/shared/permissions";
import { cn } from "@/shared/lib/utils";
import { ActiveFilterChips, FiltersPopover } from "./filters-popover";
import { AdvancedFilterChips } from "./advanced-filter/advanced-filter-chips";
import { AdvancedFilterPopover } from "./advanced-filter/advanced-filter-popover";
import type { AdvancedFilterConfig, AdvancedFilterCondition } from "./advanced-filter/types";
import { parseConditions, serializeConditions } from "./advanced-filter/serialize";
import { DataTablePagination } from "./data-table-pagination";
import { DataTableToolbar } from "./data-table-toolbar";
import { ColumnVisibilityMenu, useColumnVisibility, type ColumnVisibilityColumn } from "./column-visibility-menu";
import { useDataTableState, type PageSize } from "./use-data-table-state";
import type { DataTableColumn, DataTableParamValue, DataTableQueryParams, FilterDef, PageResult } from "./types";

const SKELETON_ROWS = 8;
const GENERIC_LOAD_ERROR = "No se pudieron cargar los datos. Inténtalo de nuevo.";
/** Ids de la columna de acciones (fija a la derecha). */
const ACTIONS_COLUMN_IDS: readonly string[] = ["actions", "acciones"];
const STICKY_SHADOW_LEFT = "shadow-[10px_0_12px_-10px_rgba(20,20,20,.12)]";
const STICKY_SHADOW_RIGHT = "shadow-[-10px_0_12px_-10px_rgba(20,20,20,.12)]";
const BODY_CELL_CLASS = "border-b border-border px-3 py-2.5 uppercase [&_.chip]:normal-case";
/** Nombre del parámetro de URL (sin prefijo) donde viven las condiciones del Filtro avanzado. */
const ADVANCED_FILTER_KEY = "filters";

/**
 * Clave que recibe el backend para exportar una columna. Devuelve undefined si la columna
 * no debe exportarse (meta.exportable === false) o no tiene dato (sin exportKey ni accessorKey).
 */
function exportKeyOf<T extends RowData>(column: DataTableColumn<T>): string | undefined {
  if (column.meta.exportable === false) return undefined;
  if (column.meta.exportKey) return column.meta.exportKey;
  if ("accessorKey" in column && typeof column.accessorKey === "string") return column.accessorKey;
  return undefined;
}

/** Copia de los parámetros con `filters` (JSON del filtro avanzado); sin condiciones, la clave se quita. */
function withFilterParam(params: DataTableQueryParams, filters: string | undefined): DataTableQueryParams {
  const next: DataTableQueryParams = { ...params, filters };
  if (filters === undefined) delete next.filters;
  return next;
}

export interface DataTableExportConfig {
  endpoint: string;
  /** Nombre del parámetro de formato que espera el endpoint de exportación. Por defecto "format". */
  formatParam?: string;
  /** Permiso requerido para ver los botones de exportación. Sin valor, no exige permiso. */
  permission?: string;
}

export interface DataTableProps<T extends RowData> {
  /** Identificador estable: clave de preferencias de columnas en localStorage. */
  tableId: string;
  columns: DataTableColumn<T>[];
  filters?: FilterDef[];
  /** Prefijo de la query de TanStack; los parámetros de la tabla se agregan al final. */
  queryKey: readonly unknown[];
  fetcher: (params: DataTableQueryParams) => Promise<PageResult<T>>;
  searchPlaceholder?: string;
  uppercaseSearch?: boolean;
  /** Oculta el buscador de la barra. Para módulos cuyo endpoint no admite `search`. Por defecto false. */
  hideSearch?: boolean;
  exportConfig?: DataTableExportConfig;
  /** Botones extra en la barra superior. */
  toolbarActions?: ReactNode;
  onRowClick?: (row: T) => void;
  getRowId: (row: T) => string;
  /** Prefijo de los parámetros de URL (p. ej. "g_") para varias tablas en una página. */
  urlPrefix?: string;
  emptyTitle?: string;
  emptyDescription?: string;
  /**
   * Filtro avanzado global. Sus condiciones se guardan en la URL (`${urlPrefix}filters`), se envían
   * como `filters` (JSON) al fetcher y al export.
   */
  advancedFilter?: AdvancedFilterConfig;
  /**
   * Parámetros fijos del módulo (p. ej. fecha de corte). Se mezclan en los parámetros de la petición,
   * así llegan al fetcher, a la clave de query y al export.
   */
  extraParams?: Record<string, string | number | undefined>;
  /**
   * Parámetros que solo viajan al export (p. ej. listas repetidas que el fetcher lee de su propio estado).
   * Se mezclan sobre los parámetros de la tabla; la query del listado no cambia por ellos.
   */
  exportParams?: Record<string, DataTableParamValue>;
  /** Tamaño de página inicial (opcional). Por defecto 25; los módulos que lo necesiten pasan 50. */
  defaultPageSize?: PageSize;
}

/**
 * Tabla genérica con búsqueda, filtros, orden, paginación y export.
 * El estado vive en la URL. Orden y paginación se resuelven en el backend (fetcher).
 */
export function DataTable<T extends RowData>({
  tableId,
  columns,
  filters,
  queryKey,
  fetcher,
  searchPlaceholder,
  uppercaseSearch = false,
  hideSearch = false,
  exportConfig,
  toolbarActions,
  onRowClick,
  getRowId,
  urlPrefix,
  emptyTitle = "Sin registros",
  emptyDescription,
  advancedFilter,
  extraParams,
  exportParams: exportExtraParams,
  defaultPageSize,
}: DataTableProps<T>) {
  const filterDefs = filters ?? [];
  const { can } = usePermissions();
  const canExport = exportConfig !== undefined && (exportConfig.permission === undefined || can(exportConfig.permission));
  const { state, setSearch, setPage, setSize, setSort, setFilter, clearFilters, queryParams } = useDataTableState({
    filterKeys: advancedFilter
      ? [...filterDefs.map((def) => def.key), ADVANCED_FILTER_KEY]
      : filterDefs.map((def) => def.key),
    multiKeys: filterDefs.filter((def) => def.type === "multi-select").map((def) => def.key),
    urlPrefix,
    defaultPageSize,
  });

  // Condiciones del filtro avanzado: se leen de la URL y se descartan las inválidas.
  const rawAdvanced = state.filters[ADVANCED_FILTER_KEY];
  const advancedConditions: AdvancedFilterCondition[] = advancedFilter
    ? parseConditions(typeof rawAdvanced === "string" ? rawAdvanced : undefined, advancedFilter.fields)
    : [];
  const advancedParam = serializeConditions(advancedConditions);
  // Parámetros reales de la petición: solo cambian si la tabla declara el filtro avanzado.
  const baseParams: DataTableQueryParams = extraParams ? { ...queryParams, ...extraParams } : queryParams;
  const requestParams: DataTableQueryParams = advancedFilter
    ? withFilterParam(baseParams, advancedParam)
    : baseParams;

  function handleAdvancedChange(next: AdvancedFilterCondition[]) {
    setFilter(ADVANCED_FILTER_KEY, serializeConditions(next));
  }

  const columnInfos: ColumnVisibilityColumn[] = columns.map((column) => ({
    id: column.id,
    label: column.meta.label,
    hideable: column.meta.hideable ?? true,
    defaultHidden: column.meta.defaultHidden ?? false,
  }));
  const { visibility, setVisible, showAll, reset } = useColumnVisibility(tableId, columnInfos);
  const visibleColumns = columns.filter((column) => visibility[column.id]);
  const hasFooter = visibleColumns.some((column) => column.meta.footer);
  const hideableCount = columnInfos.filter((column) => column.hideable).length;

  const query = useQuery({
    queryKey: [...queryKey, "data-table", tableId, requestParams],
    queryFn: () => fetcher(requestParams),
    placeholderData: keepPreviousData,
  });

  const rows = query.data?.items ?? [];
  const total = query.data?.total ?? 0;

  const sorting: SortingState = state.sort
    ? [{ id: state.sort.replace(/^-/, ""), desc: state.sort.startsWith("-") }]
    : [];

  function handleSortingChange(updater: Updater<SortingState>) {
    const next = typeof updater === "function" ? updater(sorting) : updater;
    const first = next[0];
    setSort(first ? `${first.desc ? "-" : ""}${first.id}` : undefined);
  }

  const table = useLegacyTable<T>({
    data: rows,
    columns,
    getRowId,
    state: { sorting, columnVisibility: visibility },
    onSortingChange: handleSortingChange,
    manualSorting: true,
    manualPagination: true,
  });

  const exportParams: Record<string, unknown> = {
    ...Object.fromEntries(Object.entries(requestParams).filter(([key]) => key !== "page" && key !== "size")),
    ...exportExtraParams,
  };
  const exportKeys = visibleColumns
    .map((column) => exportKeyOf(column))
    .filter((key): key is string => key !== undefined);
  const visibleCount = visibleColumns.length;

  const errorMessage = query.error ? (isApiError(query.error) ? query.error.message : GENERIC_LOAD_ERROR) : null;

  const right = (
    <>
      {filterDefs.length > 0 ? (
        <FiltersPopover filters={filterDefs} values={state.filters} labels={state.filterLabels} onSetFilter={setFilter} />
      ) : null}
      {advancedFilter ? (
        <AdvancedFilterPopover
          fields={advancedFilter.fields}
          conditions={advancedConditions}
          onChange={handleAdvancedChange}
        />
      ) : null}
      {hideableCount > 0 ? (
        <ColumnVisibilityMenu
          columns={columnInfos}
          visibility={visibility}
          onToggle={setVisible}
          onShowAll={showAll}
          onReset={reset}
        />
      ) : null}
      {canExport && exportConfig ? (
        <ExportButtons
          endpoint={exportConfig.endpoint}
          params={exportParams}
          columns={exportKeys}
          formatParam={exportConfig.formatParam}
        />
      ) : null}
      {toolbarActions}
    </>
  );

  return (
    <div className="flex min-h-0 min-w-0 flex-col [@media(min-width:768px)_and_(min-height:560px)]:flex-1">
      <div className="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[20px] border border-border bg-card shadow-[0_1px_2px_rgba(20,20,20,.04),0_8px_24px_rgba(20,20,20,.05)] [@media(min-width:768px)_and_(min-height:560px)]:flex-1">
        <DataTableToolbar
          search={state.search}
          onSearchChange={setSearch}
          searchPlaceholder={searchPlaceholder}
          uppercaseSearch={uppercaseSearch}
          hideSearch={hideSearch}
          right={right}
        />
        <ActiveFilterChips
          filters={filterDefs}
          values={state.filters}
          labels={state.filterLabels}
          onRemove={(key) => setFilter(key, undefined)}
          onClear={clearFilters}
        />
        {advancedFilter ? (
          <AdvancedFilterChips
            fields={advancedFilter.fields}
            conditions={advancedConditions}
            onRemove={(index) => handleAdvancedChange(advancedConditions.filter((_, i) => i !== index))}
          />
        ) : null}

        <DataTablePagination
          page={state.page}
          size={state.size}
          total={total}
          onPageChange={setPage}
          onSizeChange={setSize}
        />

        {errorMessage ? (
          <Alert variant="destructive" className="m-4">
            <AlertCircleIcon aria-hidden="true" />
            <AlertDescription className="flex flex-col items-start gap-2">
              <span>{errorMessage}</span>
              <AppButton type="button" variant="outline" size="sm" onClick={() => void query.refetch()}>
                Reintentar
              </AppButton>
            </AlertDescription>
          </Alert>
        ) : null}

        <TableScrollArea
          barPlacement="static"
          className="flex min-h-0 flex-col [@media(min-width:768px)_and_(min-height:560px)]:flex-1"
          scrollerClassName="min-h-0 max-h-[65vh] [@media(min-width:768px)_and_(min-height:560px)]:max-h-none [@media(min-width:768px)_and_(min-height:560px)]:flex-1"
        >
          <table data-slot="table" className="w-full caption-bottom border-separate border-spacing-0 text-sm">
            <TableHeader>
              {table.getHeaderGroups().map((headerGroup) => (
                <TableRow key={headerGroup.id} className="hover:bg-transparent">
                  {headerGroup.headers.map((header, index) => {
                    const column = header.column;
                    const canSort = column.getCanSort();
                    const sortState = column.getIsSorted();
                    const SortIcon = sortState === "asc" ? ArrowUpIcon : sortState === "desc" ? ArrowDownIcon : ArrowUpDownIcon;
                    const ariaSort = !canSort ? undefined : sortState === "asc" ? "ascending" : sortState === "desc" ? "descending" : "none";
                    const isActions = ACTIONS_COLUMN_IDS.includes(column.id);
                    const isLeading = index === 0 && !isActions;

                    return (
                      <TableHead
                        key={header.id}
                        aria-sort={ariaSort}
                        data-pinned={isLeading ? "left" : isActions ? "right" : undefined}
                        className={cn(
                          "h-10 bg-card-2 px-3 text-xs font-semibold tracking-wider whitespace-nowrap text-muted-foreground uppercase border-b border-border",
                          "sticky top-0 z-[3]",
                          isLeading && `left-0 z-[5] max-sm:left-auto max-sm:shadow-none ${STICKY_SHADOW_LEFT}`,
                          isActions && `right-0 z-[5] max-sm:right-auto max-sm:shadow-none ${STICKY_SHADOW_RIGHT}`,
                        )}
                      >
                        {header.isPlaceholder ? null : canSort ? (
                          <button
                            type="button"
                            onClick={() => column.toggleSorting()}
                            className="inline-flex items-center gap-1.5 text-xs font-semibold tracking-wider text-muted-foreground uppercase hover:text-foreground"
                          >
                            {flexRender(column.columnDef.header, header.getContext())}
                            <SortIcon className={cn("size-3.5", sortState ? "text-foreground" : "opacity-50")} aria-hidden="true" />
                          </button>
                        ) : (
                          flexRender(column.columnDef.header, header.getContext())
                        )}
                      </TableHead>
                    );
                  })}
                </TableRow>
              ))}
            </TableHeader>

            <TableBody className={cn(query.isPlaceholderData && "opacity-60 transition-opacity")}>
              {query.isPending ? (
                Array.from({ length: SKELETON_ROWS }, (_, rowIndex) => (
                  <TableRow key={`skeleton-${rowIndex}`} className="hover:bg-transparent">
                    {Array.from({ length: visibleCount }, (_, cellIndex) => (
                      <TableCell key={cellIndex} className={BODY_CELL_CLASS}>
                        <div className="skeleton-shimmer h-4 w-full rounded-md" />
                      </TableCell>
                    ))}
                  </TableRow>
                ))
              ) : rows.length === 0 ? null : (
                table.getRowModel().rows.map((row) => (
                  <TableRow
                    key={row.id}
                    onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                    className={cn("group hover:bg-card-2", onRowClick && "cursor-pointer")}
                  >
                    {row.getVisibleCells().map((cell, index) => {
                      const isActions = ACTIONS_COLUMN_IDS.includes(cell.column.id);
                      const isLeading = index === 0 && !isActions;
                      return (
                        <TableCell
                          key={cell.id}
                          data-pinned={isLeading ? "left" : isActions ? "right" : undefined}
                          className={cn(
                            BODY_CELL_CLASS,
                            cell.column.columnDef.meta?.normalCase && "normal-case",
                            isLeading && `sticky left-0 z-[2] bg-card group-hover:bg-card-2 max-sm:static max-sm:shadow-none ${STICKY_SHADOW_LEFT}`,
                            isActions && `sticky right-0 z-[2] bg-card group-hover:bg-card-2 max-sm:static max-sm:shadow-none ${STICKY_SHADOW_RIGHT}`,
                          )}
                        >
                          {flexRender(cell.column.columnDef.cell, cell.getContext())}
                        </TableCell>
                      );
                    })}
                  </TableRow>
                ))
              )}
            </TableBody>

            {hasFooter ? (
              <TableFooter className="border-t bg-transparent font-semibold tabular-nums normal-case">
                <TableRow className="hover:bg-transparent">
                  {visibleColumns.map((column) => (
                    <TableCell key={column.id} className="px-3 py-2.5">
                      {column.meta.footer ? column.meta.footer(query.data?.summary) : null}
                    </TableCell>
                  ))}
                </TableRow>
              </TableFooter>
            ) : null}
          </table>

          {!query.isPending && rows.length === 0 && !errorMessage ? (
            <div className="sticky left-0 flex w-full flex-col items-center justify-center gap-2 px-4 py-12 text-center">
              <EmptyState icon={InboxIcon} title={emptyTitle} description={emptyDescription} />
            </div>
          ) : null}
        </TableScrollArea>
      </div>
    </div>
  );
}
