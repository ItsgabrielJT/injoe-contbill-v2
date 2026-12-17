"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Parámetro de URL de la nota abierta en el drawer (?nota=12). */
export const PARAMETRO_NOTA = "nota";

/** Lee ?nota=12. Devuelve null si no existe o no es un id válido. */
export function parseNotaParam(raw: string | null): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/**
 * Nota abierta en el drawer, guardada en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function useNotaUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const notaId = parseNotaParam(searchParams.get(PARAMETRO_NOTA));

  const actualizar = useCallback(
    (mutar: (params: URLSearchParams) => void) => {
      const params = new URLSearchParams(window.location.search);
      mutar(params);
      const query = params.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  const abrir = useCallback((id: number) => actualizar((params) => params.set(PARAMETRO_NOTA, String(id))), [actualizar]);

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_NOTA)), [actualizar]);

  return { notaId, abrir, cerrar };
}
