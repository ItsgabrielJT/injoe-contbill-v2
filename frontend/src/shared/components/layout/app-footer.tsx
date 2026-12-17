"use client";

import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { NOMBRE_SISTEMA } from "@/shared/lib/brand";

/** Pie del área de contenido: copyright, empresa, punto y estado. */
export function AppFooter() {
  const { sesion, empresaActiva, puntoActivo } = useSesionContext();

  if (!sesion) {
    return null;
  }

  const year = new Date().getFullYear();

  return (
    <footer className="flex flex-none flex-wrap items-center justify-between gap-2 border-t border-border py-2.5 text-xs text-muted-foreground uppercase">
      <span>
        © {year} {NOMBRE_SISTEMA}
      </span>
      <span className="inline-flex flex-wrap items-center gap-1.5">
        <span aria-hidden="true" className="size-2 rounded-full bg-status-success-fg" />
        <span>
          EMPRESA: {empresaActiva?.nombre ?? "—"} · PUNTO: {puntoActivo ? `${puntoActivo.codigo} ${puntoActivo.nombre}` : "—"}
        </span>
      </span>
    </footer>
  );
}
