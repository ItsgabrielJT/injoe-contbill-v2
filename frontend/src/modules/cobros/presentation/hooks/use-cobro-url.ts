"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Parámetro de URL del cobro abierto en el drawer (?cobro=12). */
export const PARAMETRO_COBRO = "cobro";

/** Lee ?cobro=12. Devuelve null si no existe o no es un id válido. */
export function parseCobroParam(raw: string | null): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/**
 * Cobro abierto en el drawer, guardado en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function useCobroUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const cobroId = parseCobroParam(searchParams.get(PARAMETRO_COBRO));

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
    (id: number) => actualizar((params) => params.set(PARAMETRO_COBRO, String(id))),
    [actualizar],
  );

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_COBRO)), [actualizar]);

  return { cobroId, abrir, cerrar };
}
