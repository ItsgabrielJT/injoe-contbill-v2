"use client";

import { Columns3Icon } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/shared/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/shared/components/ui/dropdown-menu";

export interface ColumnVisibilityColumn {
  id: string;
  label: string;
  hideable: boolean;
  defaultHidden: boolean;
}

/** Mapa id -> visible (true) u oculto (false). */
export type ColumnVisibilityMap = Record<string, boolean>;

function storageKey(tableId: string): string {
  return `datatable:${tableId}:columns`;
}

function isBooleanRecord(value: unknown): value is Record<string, boolean> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.values(value).every((item) => typeof item === "boolean")
  );
}

function readStoredOverrides(tableId: string): Record<string, boolean> {
  try {
    const raw = window.localStorage.getItem(storageKey(tableId));
    if (!raw) {
      return {};
    }
    const parsed: unknown = JSON.parse(raw);
    return isBooleanRecord(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function writeStoredOverrides(tableId: string, overrides: Record<string, boolean>): void {
  try {
    window.localStorage.setItem(storageKey(tableId), JSON.stringify(overrides));
  } catch {
    // Sin localStorage (modo privado o cuota): la preferencia dura solo en memoria.
  }
}

/**
 * Visibilidad de columnas persistida en localStorage (`datatable:<tableId>:columns`).
 * Sin preferencia guardada se aplica defaultHidden. Se lee tras montar para evitar
 * diferencias entre servidor y cliente.
 */
export function useColumnVisibility(tableId: string, columns: ColumnVisibilityColumn[]) {
  const [overrides, setOverrides] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setOverrides(readStoredOverrides(tableId));
  }, [tableId]);

  const visibility: ColumnVisibilityMap = Object.fromEntries(
    columns.map((column) => {
      const visible = column.hideable ? (overrides[column.id] ?? !column.defaultHidden) : true;
      return [column.id, visible];
    }),
  );

  function setVisible(columnId: string, visible: boolean) {
    const next = { ...overrides, [columnId]: visible };
    setOverrides(next);
    writeStoredOverrides(tableId, next);
  }

  /** Muestra todas las columnas ocultables. */
  function showAll() {
    const next = Object.fromEntries(columns.filter((column) => column.hideable).map((column) => [column.id, true]));
    setOverrides(next);
    writeStoredOverrides(tableId, next);
  }

  /** Quita las preferencias guardadas: vuelve a aplicarse defaultHidden. */
  function reset() {
    setOverrides({});
    writeStoredOverrides(tableId, {});
  }

  return { visibility, setVisible, showAll, reset };
}

export interface ColumnVisibilityMenuProps {
  columns: ColumnVisibilityColumn[];
  visibility: ColumnVisibilityMap;
  onToggle: (columnId: string, visible: boolean) => void;
  onShowAll: () => void;
  onReset: () => void;
}

/** Botón "Columnas" con checkboxes de las columnas ocultables. El menú no se cierra al marcar. */
export function ColumnVisibilityMenu({ columns, visibility, onToggle, onShowAll, onReset }: ColumnVisibilityMenuProps) {
  const hideable = columns.filter((column) => column.hideable);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<Button type="button" variant="outline" className="h-10 bg-white uppercase" title="Columnas" aria-label="Columnas" />}
      >
        <Columns3Icon aria-hidden="true" />
        <span className="max-md:hidden md:max-xl:hidden">Columnas</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuGroup>
          <DropdownMenuLabel>Mostrar columnas</DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        {hideable.map((column) => (
          <DropdownMenuCheckboxItem
            key={column.id}
            checked={visibility[column.id]}
            closeOnClick={false}
            onCheckedChange={(checked) => onToggle(column.id, checked)}
          >
            {column.label}
          </DropdownMenuCheckboxItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem closeOnClick={false} onClick={onShowAll}>
          Mostrar todas
        </DropdownMenuItem>
        <DropdownMenuItem closeOnClick={false} onClick={onReset}>
          Restablecer
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
