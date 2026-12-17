"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { INVENTARIO_KEY } from "@/modules/inventario/domain/query-keys";
import { PROVEEDORES_KEY } from "@/modules/proveedores/domain/query-keys";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import type { FilaLoteHomologacion, HomologacionInput } from "../../domain/entities";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

/** Claves que una homologación también refresca: el precio de proveedor vive en productos y el alta de proveedor en proveedores. */
const CLAVES_AFECTADAS: readonly string[] = [COMPROBANTES_KEY, "productos", INVENTARIO_KEY, PROVEEDORES_KEY];

/** Mutaciones de homologación de ítems. Todas refrescan comprobantes, productos y proveedores. */
export function useHomologacion() {
  const queryClient = useQueryClient();

  async function invalidarTodo() {
    await Promise.all(CLAVES_AFECTADAS.map((key) => queryClient.invalidateQueries({ queryKey: [key] })));
  }

  const homologar = useMutation({
    mutationFn: (args: { comprobanteId: number; itemId: number; homologacion: HomologacionInput }) =>
      comprobantesApi.homologarItem(args.comprobanteId, args.itemId, args.homologacion),
    onSuccess: async () => {
      toast.success("Ítem homologado");
      await invalidarTodo();
    },
    onError: (error) => toast.error(mensajeError(error)),
  });

  const lote = useMutation({
    mutationFn: (filas: FilaLoteHomologacion[]) => comprobantesApi.homologarLote(filas),
    onSuccess: async () => {
      toast.success("Ítems homologados");
      await invalidarTodo();
    },
    onError: (error) => toast.error(mensajeError(error)),
  });

  const deshacer = useMutation({
    mutationFn: (args: { comprobanteId: number; itemId: number }) =>
      comprobantesApi.deshacerHomologacion(args.comprobanteId, args.itemId),
    onSuccess: async () => {
      toast.success("Homologación deshecha");
      await invalidarTodo();
    },
    onError: (error) => toast.error(mensajeError(error)),
  });

  return { homologar, lote, deshacer };
}
