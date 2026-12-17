"use client";

import { ChevronLeftIcon, ChevronRightIcon, ChevronsLeftIcon, ChevronsRightIcon } from "lucide-react";
import { useId } from "react";
import { Button } from "@/shared/components/ui/button";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { PAGE_SIZES, type PageSize } from "./use-data-table-state";

const PAGE_SIZE_OPTIONS: SimpleSelectOption<PageSize>[] = PAGE_SIZES.map((size) => ({
  value: size,
  label: String(size),
}));

export interface DataTablePaginationProps {
  page: number;
  size: PageSize;
  total: number;
  onPageChange: (page: number) => void;
  onSizeChange: (size: PageSize) => void;
}

/** Paginación compacta en una fila (encima de la tabla): rango a la izquierda, tamaño y navegación a la derecha. */
export function DataTablePagination({ page, size, total, onPageChange, onSizeChange }: DataTablePaginationProps) {
  const pageCount = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(page, 1), pageCount);
  const from = total === 0 ? 0 : (current - 1) * size + 1;
  const to = Math.min(current * size, total);
  const isFirst = current <= 1;
  const isLast = current >= pageCount;
  const sizeId = useId();

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2 text-[13px]">
      <p className="text-muted-foreground">
        Mostrando {from}–{to} de {total}
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-muted-foreground">
          <label htmlFor={sizeId} className="max-sm:sr-only">Filas por página</label>
          <div className="w-20">
            <SimpleSelect<PageSize>
              id={sizeId}
              options={PAGE_SIZE_OPTIONS}
              value={size}
              onChange={(next) => {
                if (next !== null) {
                  onSizeChange(next);
                }
              }}
            />
          </div>
        </div>
        <div className="flex items-center gap-1">
          <Button className="uppercase" type="button" variant="outline" size="icon-sm" aria-label="Primera página" disabled={isFirst} onClick={() => onPageChange(1)}>
            <ChevronsLeftIcon aria-hidden="true" />
          </Button>
          <Button className="uppercase" type="button" variant="outline" size="icon-sm" aria-label="Página anterior" disabled={isFirst} onClick={() => onPageChange(current - 1)}>
            <ChevronLeftIcon aria-hidden="true" />
          </Button>
          <span className="px-1.5 text-foreground">
            Página {current} de {pageCount}
          </span>
          <Button className="uppercase" type="button" variant="outline" size="icon-sm" aria-label="Página siguiente" disabled={isLast} onClick={() => onPageChange(current + 1)}>
            <ChevronRightIcon aria-hidden="true" />
          </Button>
          <Button className="uppercase" type="button" variant="outline" size="icon-sm" aria-label="Última página" disabled={isLast} onClick={() => onPageChange(pageCount)}>
            <ChevronsRightIcon aria-hidden="true" />
          </Button>
        </div>
      </div>
    </div>
  );
}
