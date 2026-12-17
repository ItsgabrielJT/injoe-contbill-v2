"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckIcon, ChevronsUpDownIcon, SearchIcon, XIcon } from "lucide-react";
import { useMemo, useState } from "react";
import { fieldControlClass } from "@/shared/components/field-styles";
import { Badge } from "@/shared/components/ui/badge";
import { Input } from "@/shared/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/shared/components/ui/popover";
import { useDebouncedValue } from "@/shared/hooks/use-debounced-value";
import { cn } from "@/shared/lib/utils";
import type { TipoRetencionProveedor } from "../../domain/entities";
import { formatRetentionLabel } from "../../domain/labels";
import { listarTiposRetencionProveedor } from "../../infrastructure/proveedores-api";

/** Máximo de retenciones por proveedor (espeja la validación del backend). */
export const MAX_RETENCIONES_PROVEEDOR = 20;

const TAMANIO_CATALOGO = 50;

export interface RetencionesMultiSelectProps {
  id?: string;
  value: number[];
  /** Retenciones ya asignadas (edición) para mostrar etiquetas aunque no estén en la búsqueda actual. */
  initialItems?: TipoRetencionProveedor[];
  onChange: (nextIds: number[]) => void;
  disabled?: boolean;
  ariaInvalid?: boolean;
}

/** Selector múltiple con buscador sobre /tipos-retencion/ (solo activas) y chips removibles. */
export function RetencionesMultiSelect({
  id,
  value,
  initialItems = [],
  onChange,
  disabled = false,
  ariaInvalid,
}: Readonly<RetencionesMultiSelectProps>) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const busquedaDebounced = useDebouncedValue(search.trim(), 250);

  const catalogoQuery = useQuery({
    queryKey: ["proveedores", "tipos-retencion", "busqueda", busquedaDebounced],
    queryFn: () => listarTiposRetencionProveedor({ search: busquedaDebounced || undefined, size: TAMANIO_CATALOGO }),
    enabled: open,
  });

  const catalogoCompletoQuery = useQuery({
    queryKey: ["proveedores", "tipos-retencion", "todas"],
    queryFn: () => listarTiposRetencionProveedor({ size: TAMANIO_CATALOGO }),
  });

  const itemsPorId = useMemo(() => {
    const mapa = new Map<number, TipoRetencionProveedor>();
    for (const item of initialItems) {
      mapa.set(item.id, item);
    }
    for (const item of catalogoCompletoQuery.data ?? []) {
      mapa.set(item.id, item);
    }
    for (const item of catalogoQuery.data ?? []) {
      mapa.set(item.id, item);
    }
    return mapa;
  }, [initialItems, catalogoCompletoQuery.data, catalogoQuery.data]);

  const opciones = catalogoQuery.data ?? [];
  const seleccionados = useMemo(() => new Set(value), [value]);
  const limiteAlcanzado = value.length >= MAX_RETENCIONES_PROVEEDOR;

  function alternar(retencionId: number) {
    if (seleccionados.has(retencionId)) {
      onChange(value.filter((item) => item !== retencionId));
      return;
    }
    if (limiteAlcanzado) {
      return;
    }
    onChange([...value, retencionId]);
  }

  function quitar(retencionId: number) {
    onChange(value.filter((item) => item !== retencionId));
  }

  return (
    <div className="flex flex-col gap-2">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          id={id}
          type="button"
          disabled={disabled}
          aria-invalid={ariaInvalid || undefined}
          className={cn(
            fieldControlClass,
            "flex h-10 w-full items-center justify-between gap-2 px-3 text-left text-sm font-normal",
            value.length === 0 ? "text-muted-foreground" : "text-foreground",
          )}
        >
          <span className="truncate">
            {value.length === 0
              ? "Seleccionar retenciones (opcional)…"
              : `${value.length} ${value.length === 1 ? "retención seleccionada" : "retenciones seleccionadas"}`}
          </span>
          <ChevronsUpDownIcon className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
        </PopoverTrigger>

        <PopoverContent align="start" className="w-[var(--radix-popover-trigger-width)] min-w-72 p-2">
          <div className="relative mb-2">
            <SearchIcon
              className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Buscar por código SRI, tipo o nombre…"
              className="h-9 pl-8 text-sm"
            />
          </div>

          <div className="max-h-56 overflow-y-auto">
            {catalogoQuery.isLoading ? (
              <p className="px-2 py-3 text-center text-xs text-muted-foreground">Cargando retenciones…</p>
            ) : catalogoQuery.isError ? (
              <p className="px-2 py-3 text-center text-xs text-destructive">No se pudieron cargar las retenciones.</p>
            ) : opciones.length === 0 ? (
              <p className="px-2 py-3 text-center text-xs text-muted-foreground">
                No hay retenciones disponibles para la búsqueda.
              </p>
            ) : (
              <ul className="flex flex-col gap-0.5" role="listbox" aria-multiselectable="true">
                {opciones.map((opcion) => {
                  const seleccionado = seleccionados.has(opcion.id);
                  const bloqueado = !seleccionado && limiteAlcanzado;
                  return (
                    <li key={opcion.id}>
                      <button
                        type="button"
                        role="option"
                        aria-selected={seleccionado}
                        aria-disabled={bloqueado || undefined}
                        disabled={bloqueado}
                        onClick={() => alternar(opcion.id)}
                        className={cn(
                          "flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors disabled:opacity-50",
                          seleccionado ? "bg-muted font-medium text-foreground" : "hover:bg-muted",
                        )}
                      >
                        <span
                          className={cn(
                            "flex size-4 shrink-0 items-center justify-center rounded border",
                            seleccionado ? "border-primary bg-primary text-primary-foreground" : "border-input bg-background",
                          )}
                        >
                          {seleccionado ? <CheckIcon className="size-3" aria-hidden="true" /> : null}
                        </span>
                        <span className="min-w-0 flex-1 break-words">{formatRetentionLabel(opcion)}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </PopoverContent>
      </Popover>

      <p className="text-xs text-muted-foreground">
        Máximo {MAX_RETENCIONES_PROVEEDOR} retenciones. {value.length} de {MAX_RETENCIONES_PROVEEDOR} seleccionadas.
      </p>

      {value.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {value.map((retencionId) => {
            const item = itemsPorId.get(retencionId);
            const etiqueta = item ? formatRetentionLabel(item) : `Retención #${retencionId}`;
            return (
              <Badge
                key={retencionId}
                variant="secondary"
                className="flex max-w-full items-center gap-1.5 py-1 pr-1.5 pl-2.5 text-xs font-normal"
              >
                <span className="truncate">{etiqueta}</span>
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => quitar(retencionId)}
                  aria-label={`Quitar ${etiqueta}`}
                  className="rounded-full p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  <XIcon className="size-3" aria-hidden="true" />
                </button>
              </Badge>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
