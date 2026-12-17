"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Parámetro de URL del tercero con estado de cuenta abierto: ?tercero=12. */
export const PARAMETRO_TERCERO = "tercero";
const PATRON_ID = /^\d+$/;

/** Lee ?tercero=12. Devuelve null si no existe o no es un entero positivo. */
export function parseTerceroParam(raw: string | null): number | null {
  if (!raw || !PATRON_ID.test(raw)) return null;
  const id = Number(raw);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/**
 * Tercero con estado de cuenta abierto en el drawer, guardado en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function useTerceroUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const terceroId = parseTerceroParam(searchParams.get(PARAMETRO_TERCERO));

  const actualizar = useCallback(
    (mutar: (params: URLSearchParams) => void) => {
      const params = new URLSearchParams(window.location.search);
      mutar(params);
      const query = params.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  const abrir = useCallback(
    (id: number) => actualizar((params) => params.set(PARAMETRO_TERCERO, String(id))),
    [actualizar],
  );

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_TERCERO)), [actualizar]);

  return { terceroId, abrir, cerrar };
}
