"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { CXC_KEY } from "@/modules/cuentas-por-cobrar/domain/query-keys";
import type { CobroInput } from "../../domain/entities";
import { COBROS_KEY } from "../../domain/query-keys";
import { cobrosApi } from "../../infrastructure/cobros-api";

const ERROR_GENERICO = "NO SE PUDO COMPLETAR LA OPERACIÓN. INTÉNTELO DE NUEVO.";

/** Mensaje del backend (en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorCobro(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle del cobro (drawer). Deshabilitado mientras no hay cobro abierto. */
export function useDetalleCobro(id: number | null) {
  return useQuery({
    queryKey: [COBROS_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("COBRO NO SELECCIONADO");
      return cobrosApi.obtenerCobro(id);
    },
    enabled: id !== null,
  });
}

/** Cuotas pendientes de un cliente para el modal NUEVO COBRO. */
export function useCuotasPendientes(clienteId: number | null) {
  return useQuery({
    queryKey: [COBROS_KEY, "cuotas-pendientes", clienteId],
    queryFn: () => {
      if (clienteId === null) throw new Error("CLIENTE NO SELECCIONADO");
      return cobrosApi.cuotasPendientes(clienteId);
    },
    enabled: clienteId !== null,
  });
}

/** Acciones de cobros. Cada mutación refresca cobros y cuentas por cobrar (saldos). */
export function useAccionesCobro() {
  const queryClient = useQueryClient();

  async function invalidar() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: [COBROS_KEY] }),
      queryClient.invalidateQueries({ queryKey: [CXC_KEY] }),
    ]);
  }

  const crear = useMutation({
    mutationFn: (input: CobroInput) => cobrosApi.crearCobro(input),
    onSuccess: () => invalidar(),
  });

  const anular = useMutation({
    mutationFn: (args: { id: number; motivo: string }) => cobrosApi.anularCobro(args.id, args.motivo),
    onSuccess: () => invalidar(),
  });

  return { crear, anular };
}
