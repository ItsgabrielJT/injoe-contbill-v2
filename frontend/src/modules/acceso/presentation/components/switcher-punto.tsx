"use client";

import { useState } from "react";
import { Building2, Check, ChevronDown } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/shared/components/ui/dropdown-menu";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { formatPuntoEmision } from "../format";

/** Selector del punto de emisión activo. Lista todas las empresas y puntos de la sesión. */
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
      setError(caught instanceof Error ? caught.message : "NO SE PUDO CAMBIAR EL PUNTO");
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={cargando}
        className="inline-flex h-10 max-w-[260px] items-center gap-2.5 rounded-xl border border-border bg-card px-3 text-sm text-foreground transition-colors hover:border-primary focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60 max-md:hidden"
      >
        <Building2 className="size-4 flex-none text-primary" aria-hidden="true" />
        <span className="min-w-0 truncate font-medium uppercase">{formatPuntoEmision(puntoActivo)}</span>
        <ChevronDown className="size-4 flex-none text-muted-foreground" aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        {sesion.empresas.map((empresa) => (
          <div key={empresa.id}>
            <DropdownMenuLabel className="uppercase">{empresa.nombre}</DropdownMenuLabel>
            {empresa.puntosEmision.map((punto) => {
              const activo = punto.id === puntoActivo.id;
              return (
                <DropdownMenuItem key={punto.id} onClick={() => void handleSelect(punto.id)}>
                  <span className="min-w-0 flex-1 truncate">{formatPuntoEmision(punto)}</span>
                  {activo ? <Check className="size-4 flex-none text-primary" aria-hidden="true" /> : null}
                </DropdownMenuItem>
              );
            })}
            <DropdownMenuSeparator />
          </div>
        ))}
        {error ? <p className="px-2 py-1.5 text-xs text-destructive uppercase">{error}</p> : null}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
