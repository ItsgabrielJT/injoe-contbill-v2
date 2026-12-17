"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Parámetro de URL del pago abierto en el drawer (?pago=12). */
export const PARAMETRO_PAGO = "pago";

/** Lee ?pago=12. Devuelve null si no existe o no es un id válido. */
export function parsePagoParam(raw: string | null): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/**
 * Pago abierto en el drawer, guardado en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function usePagoUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const pagoId = parsePagoParam(searchParams.get(PARAMETRO_PAGO));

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
    (id: number) => actualizar((params) => params.set(PARAMETRO_PAGO, String(id))),
    [actualizar],
  );

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_PAGO)), [actualizar]);

  return { pagoId, abrir, cerrar };
}
