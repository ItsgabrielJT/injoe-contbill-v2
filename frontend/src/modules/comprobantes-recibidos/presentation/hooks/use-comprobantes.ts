"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

/** Detalle del comprobante (drawer). Sin id no hace la consulta. */
export function useComprobanteDetalle(id: number | null) {
  return useQuery({
    queryKey: [COMPROBANTES_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("Comprobante no seleccionado");
      return comprobantesApi.obtener(id);
    },
    enabled: id !== null,
  });
}

/** Eliminar un comprobante pendiente (borrado duro con evento ELIMINAR). */
export function useEliminarComprobante() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => comprobantesApi.eliminar(id),
    onSuccess: async () => {
      toast.success("Comprobante eliminado");
      await queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY] });
    },
    onError: (error) => toast.error(mensajeError(error)),
  });
}

/** Vuelve a consultar el XML en el SRI para un comprobante sin XML guardado. */
export function useReconsultarXml() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => comprobantesApi.reconsultarXml(id),
    onSuccess: async () => {
      toast.success("XML consultado en el SRI");
      await queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY] });
    },
    onError: (error) => toast.error(mensajeError(error)),
  });
}
