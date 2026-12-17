"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { cuentasPorCobrarApi } from "../../infrastructure/cuentas-por-cobrar-api";
import type { CambioCronogramaCxc, DocumentoRefCxc } from "../../domain/entities";
import { CXC_KEY } from "../../domain/query-keys";

const ERROR_GENERICO = "No se pudo completar la operación. inténtelo de nuevo.";

/** Mensaje del backend (ya en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorCxc(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle del documento (drawer). Deshabilitado mientras no hay documento abierto. */
export function useDocumentoCxc(ref: DocumentoRefCxc | null) {
  return useQuery({
    queryKey: [CXC_KEY, "documento", ref?.tipo ?? null, ref?.id ?? null],
    queryFn: () => {
      if (ref === null) {
        throw new Error("Documento no seleccionado");
      }
      return cuentasPorCobrarApi.obtenerDocumento(ref);
    },
    enabled: ref !== null,
  });
}

/** Edita monto o fecha de una cuota. Al guardar refresca cartera, detalle y auditoría. */
export function useEditarCuotaCxc(ref: DocumentoRefCxc | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (cambio: CambioCronogramaCxc) => {
      if (ref === null) {
        throw new Error("Documento no seleccionado");
      }
      return cuentasPorCobrarApi.editarCuota(ref, cambio);
    },
    onSuccess: async () => {
      toast.success("Cuota actualizada");
      await queryClient.invalidateQueries({ queryKey: [CXC_KEY] });
    },
  });
}

/** Vista previa de GENERAR CUENTAS ANTERIORES para el cliente elegido (o todos si es null). */
export function useVistaPreviaAnteriores(clienteId: number | null, abierto: boolean) {
  return useQuery({
    queryKey: [CXC_KEY, "anteriores", "vista-previa", clienteId],
    queryFn: () => cuentasPorCobrarApi.vistaPreviaAnteriores(clienteId),
    enabled: abierto,
  });
}

/** Genera las cuentas anteriores. Al terminar refresca cartera y auditoría. */
export function useGenerarAnteriores() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (clienteId: number | null) => cuentasPorCobrarApi.generarAnteriores(clienteId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [CXC_KEY] });
    },
  });
}
