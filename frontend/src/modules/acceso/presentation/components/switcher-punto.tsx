"use client";

import { useState } from "react";
import { Building2, Check, ChevronDown } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/shared/components/ui/dropdown-menu";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { formatPuntoEmision } from "../format";

/** Selector del punto de emisión activo. Lista las empresas de la sesión, agrupadas, con sus puntos. */
export function SwitcherPunto() {
  const { sesion, empresaActiva, puntoActivo, cambiarPunto, cargando } = useSesionContext();
  const [error, setError] = useState<string | null>(null);

  if (!sesion || !empresaActiva || !puntoActivo) {
    return null;
  }

  async function handleSelect(puntoId: number) {
    setError(null);
    try {
      await cambiarPunto(puntoId);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "No se pudo cambiar el punto de emisión");
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={cargando}
        className="inline-flex h-10 max-w-[260px] items-center gap-2 rounded-xl border border-border bg-card px-2.5 text-sm text-foreground transition-colors hover:border-primary focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60 sm:gap-2.5 sm:px-3 max-sm:max-w-[2.5rem]"
      >
        <Building2 className="size-4 flex-none text-primary" aria-hidden="true" />
        <span className="min-w-0 truncate font-medium uppercase max-sm:sr-only">{formatPuntoEmision(puntoActivo)}</span>
        <ChevronDown className="size-4 flex-none text-muted-foreground" aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        {sesion.empresas.map((empresa) => {
          const empresaEsActiva = empresa.id === empresaActiva.id;
          return (
            <DropdownMenuGroup key={empresa.id}>
              <DropdownMenuLabel className="flex items-center justify-between gap-2">
                <span className="min-w-0 truncate">{empresa.nombre}</span>
                {empresaEsActiva ? <Check className="size-4 flex-none text-primary" aria-hidden="true" /> : null}
              </DropdownMenuLabel>
              {empresa.puntosEmision.map((punto) => {
                const puntoEsActivo = punto.id === puntoActivo.id;
                return (
                  <DropdownMenuItem key={punto.id} onClick={() => void handleSelect(punto.id)}>
                    <span className="min-w-0 flex-1 truncate uppercase">{formatPuntoEmision(punto)}</span>
                    {puntoEsActivo ? <Check className="size-4 flex-none text-primary" aria-hidden="true" /> : null}
                  </DropdownMenuItem>
                );
              })}
              <DropdownMenuSeparator />
            </DropdownMenuGroup>
          );
        })}
        {error ? <p className="px-2 py-1.5 text-xs text-destructive">{error}</p> : null}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
