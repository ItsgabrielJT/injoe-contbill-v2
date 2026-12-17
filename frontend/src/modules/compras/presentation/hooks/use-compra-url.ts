"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Parámetro de URL de la compra abierta en el drawer (?compra=12). */
export const PARAMETRO_COMPRA = "compra";

/** Lee ?compra=12. Devuelve null si no existe o no es un id válido. */
export function parseCompraParam(raw: string | null): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/**
 * Compra abierta en el drawer, guardada en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function useCompraUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const compraId = parseCompraParam(searchParams.get(PARAMETRO_COMPRA));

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
    (id: number) => actualizar((params) => params.set(PARAMETRO_COMPRA, String(id))),
    [actualizar],
  );

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_COMPRA)), [actualizar]);

  return { compraId, abrir, cerrar };
}
