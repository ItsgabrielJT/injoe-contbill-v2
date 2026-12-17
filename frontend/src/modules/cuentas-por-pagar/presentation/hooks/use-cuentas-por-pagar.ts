"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { cuentasPorPagarApi } from "../../infrastructure/cuentas-por-pagar-api";
import type { CambioCronogramaCxp, DocumentoRefCxp } from "../../domain/entities";
import { CXP_KEY } from "../../domain/query-keys";

const ERROR_GENERICO = "No se pudo completar la operación. inténtelo de nuevo.";

/** Mensaje del backend (ya en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorCxp(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle del documento (drawer). Deshabilitado mientras no hay documento abierto. */
export function useDocumentoCxp(ref: DocumentoRefCxp | null) {
  return useQuery({
    queryKey: [CXP_KEY, "documento", ref?.tipo ?? null, ref?.id ?? null],
    queryFn: () => {
      if (ref === null) {
        throw new Error("Documento no seleccionado");
      }
      return cuentasPorPagarApi.obtenerDocumento(ref);
    },
    enabled: ref !== null,
  });
}

/** Edita monto o fecha de una cuota. Al guardar refresca cartera, detalle y auditoría. */
export function useEditarCuotaCxp(ref: DocumentoRefCxp | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (cambio: CambioCronogramaCxp) => {
      if (ref === null) {
        throw new Error("Documento no seleccionado");
      }
      return cuentasPorPagarApi.editarCuota(ref, cambio);
    },
    onSuccess: async () => {
      toast.success("Cuota actualizada");
      await queryClient.invalidateQueries({ queryKey: [CXP_KEY] });
    },
  });
}
