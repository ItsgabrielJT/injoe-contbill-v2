"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";

/**
 * Mantiene la caché de TanStack Query alineada con la sesión:
 * - Si cambia el usuario, la empresa o el punto de emisión, descarta la caché anterior.
 * - Al cerrar sesión (sin sesión) limpia toda la caché.
 * No renderiza nada; debe montarse dentro de QueryProvider y SesionProvider.
 */
export function QueryCacheSync() {
  const queryClient = useQueryClient();
  const { sesion } = useSesionContext();
  const contextKey = sesion
    ? `${sesion.usuario.id}:${sesion.empresaId ?? "-"}:${sesion.puntoEmisionId ?? "-"}`
    : null;
  // undefined = aún no se ha observado ninguna sesión (primer montaje).
  const previousKey = useRef<string | null | undefined>(undefined);

  useEffect(() => {
    const before = previousKey.current;
    previousKey.current = contextKey;

    if (before === undefined || before === contextKey) {
      return;
    }
    queryClient.removeQueries();
  }, [contextKey, queryClient]);

  return null;
}
