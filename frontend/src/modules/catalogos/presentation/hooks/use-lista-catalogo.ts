"use client";

import { useQuery } from "@tanstack/react-query";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { RegistroCatalogo } from "@/modules/catalogos/domain/entities";
import type { RecursoCatalogo } from "@/modules/catalogos/infrastructure/catalogos-api";

/** Lista completa de un catálogo para selectores (sin paginar en la UI). */
export function useListaCatalogo<T extends RegistroCatalogo, I>(recurso: RecursoCatalogo<T, I>, activo?: boolean) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  return useQuery({
    queryKey: ["catalogos", recurso.ruta, "todos", activo === undefined ? "todos" : String(activo)],
    queryFn: () => recurso.listarTodos(token, { activo }),
    enabled: token !== "",
  });
}
