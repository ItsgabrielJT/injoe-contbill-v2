"use client";

import { SearchIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Input } from "@/shared/components/ui/input";
import { useDebouncedValue } from "@/shared/hooks/use-debounced-value";
import { toUpperInputValue } from "@/shared/lib/text";
import { cn } from "@/shared/lib/utils";
import { fieldControlClass } from "../field-styles";

const SEARCH_DEBOUNCE_MS = 400;
const MIN_SEARCH_CHARS = 3;

export interface DataTableToolbarProps {
  /** Búsqueda confirmada (valor de la URL). */
  search: string;
  onSearchChange: (value: string) => void;
  searchPlaceholder?: string;
  /** Transforma el texto del buscador a MAYÚSCULAS al escribir. */
  uppercaseSearch?: boolean;
  /** Slot derecho: filtros, columnas, export y acciones del módulo. */
  right?: ReactNode;
  /** Oculta el buscador (módulos cuyo endpoint no admite búsqueda). Por defecto false. */
  hideSearch?: boolean;
}

/** Barra superior: búsqueda con debounce de 400 ms y slot de acciones a la derecha. */
export function DataTableToolbar({
  search,
  onSearchChange,
  searchPlaceholder = "Buscar…",
  uppercaseSearch = false,
  right,
  hideSearch = false,
}: DataTableToolbarProps) {
  const [draft, setDraft] = useState(search);
  const debouncedDraft = useDebouncedValue(draft, SEARCH_DEBOUNCE_MS);

  useEffect(() => {
    if (debouncedDraft !== search) {
      onSearchChange(debouncedDraft);
    }
  }, [debouncedDraft, search, onSearchChange]);

  const trimmedLength = draft.trim().length;

  return (
    <div className="flex flex-wrap items-center gap-3 px-4 py-3">
      {hideSearch ? null : (
      <div className="flex w-full min-w-[200px] max-w-[460px] flex-1 flex-col gap-1">
        <div className="relative">
          <SearchIcon
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            type="search"
            maxLength={100}
            value={draft}
            placeholder={searchPlaceholder}
            aria-label={searchPlaceholder}
            onChange={(event) => {
              if (uppercaseSearch) {
                toUpperInputValue(event.currentTarget);
              }
              setDraft(event.currentTarget.value);
            }}
            className={cn(fieldControlClass, "pl-9", "placeholder:normal-case", uppercaseSearch && "uppercase")}
          />
        </div>
        {trimmedLength > 0 && trimmedLength < MIN_SEARCH_CHARS ? (
          <p className="text-xs text-muted-foreground">Mínimo 3 caracteres</p>
        ) : null}
      </div>
      )}
      {right ? <div className="ml-auto flex min-w-0 flex-wrap items-center justify-end gap-2">{right}</div> : null}
    </div>
  );
}
