"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";

/** Carga de uno o varios XML. Refresca el listado con los comprobantes creados. */
export function useImportarXml() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (archivos: File[]) => comprobantesApi.importarXml(archivos),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY] });
    },
  });
}

/** Carga por claves de acceso (una o varias). Refresca el listado. */
export function useImportarClaves() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (claves: string[]) => comprobantesApi.importarClaves(claves),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY] });
    },
  });
}
