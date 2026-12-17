"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { CXP_KEY } from "@/modules/cuentas-por-pagar/domain/query-keys";
import { COMPRAS_KEY } from "@/modules/compras/domain/query-keys";
import type { PagoInput } from "../../domain/entities";
import { PAGOS_KEY } from "../../domain/query-keys";
import { pagosApi } from "../../infrastructure/pagos-api";

const ERROR_GENERICO = "NO SE PUDO COMPLETAR LA OPERACIÓN. INTÉNTELO DE NUEVO.";

/** Mensaje del backend (en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorPago(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle del pago (drawer). Deshabilitado mientras no hay pago abierto. */
export function useDetallePago(id: number | null) {
  return useQuery({
    queryKey: [PAGOS_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("PAGO NO SELECCIONADO");
      return pagosApi.obtenerPago(id);
    },
    enabled: id !== null,
  });
}

/** Cuotas pendientes de un proveedor para el modal NUEVO PAGO. */
export function useCuotasPendientes(proveedorId: number | null) {
  return useQuery({
    queryKey: [PAGOS_KEY, "cuotas-pendientes", proveedorId],
    queryFn: () => {
      if (proveedorId === null) throw new Error("PROVEEDOR NO SELECCIONADO");
      return pagosApi.cuotasPendientes(proveedorId);
    },
    enabled: proveedorId !== null,
  });
}

/** Acciones de pagos. Cada mutación refresca pagos, cartera de CxP y compras (saldos). */
export function useAccionesPago() {
  const queryClient = useQueryClient();

  async function invalidar() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: [PAGOS_KEY] }),
      queryClient.invalidateQueries({ queryKey: [CXP_KEY] }),
      queryClient.invalidateQueries({ queryKey: [COMPRAS_KEY] }),
    ]);
  }

  const crear = useMutation({
    mutationFn: (input: PagoInput) => pagosApi.crearPago(input),
    onSuccess: () => invalidar(),
  });

  const anular = useMutation({
    mutationFn: (args: { id: number; motivo: string }) => pagosApi.anularPago(args.id, args.motivo),
    onSuccess: () => invalidar(),
  });

  return { crear, anular };
}
