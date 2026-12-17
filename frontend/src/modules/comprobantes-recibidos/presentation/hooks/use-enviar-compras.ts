"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { COMPRAS_KEY } from "@/modules/compras/domain/query-keys";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

/** Envío a Compras de uno o varios comprobantes. Resultado por comprobante. */
export function useEnviarCompras() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ids: number[]) => comprobantesApi.enviarCompras(ids),
    onSuccess: async () => {
      await Promise.all(
        [COMPROBANTES_KEY, COMPRAS_KEY].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
      );
    },
    onError: (error) => toast.error(mensajeError(error)),
  });
}
