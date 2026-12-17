"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { PROVEEDORES_KEY } from "@/modules/proveedores/domain/query-keys";
import { gruposProveedorApi, useListaCatalogo } from "@/modules/catalogos";
import type { SimpleSelectOption } from "@/shared/components/simple-select";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import type { FilaRegistroProveedor } from "../../domain/entities";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

/** RUC emisores no registrados. Solo consulta cuando el modal de lote está abierto. */
export function useEmisoresNoRegistrados(habilitado: boolean) {
  return useQuery({
    queryKey: [COMPROBANTES_KEY, "emisores-no-registrados"],
    queryFn: () => comprobantesApi.listarEmisoresNoRegistrados(),
    enabled: habilitado,
  });
}

/** Registro de proveedores (individual y en lote). Resultado por fila. */
export function useRegistrarProveedores() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (filas: FilaRegistroProveedor[]) => comprobantesApi.registrarProveedoresLote(filas),
    onSuccess: async () => {
      await Promise.all(
        [COMPROBANTES_KEY, PROVEEDORES_KEY].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
      );
    },
    onError: (error) => toast.error(mensajeError(error)),
  });
}

/** Grupos de proveedor como opciones de selector (nombre en MAYÚSCULAS). */
export function useGruposProveedorOpciones() {
  const grupos = useListaCatalogo(gruposProveedorApi, true);
  const opciones: SimpleSelectOption<number>[] = (grupos.data ?? []).map((grupo) => ({
    value: grupo.id,
    label: grupo.nombre.toUpperCase(),
  }));
  return { ...grupos, opciones };
}
