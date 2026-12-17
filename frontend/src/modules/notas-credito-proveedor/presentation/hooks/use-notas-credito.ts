"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { notasCreditoProveedorApi } from "../../infrastructure/notas-credito-proveedor-api";
import type { AsignacionNc, NotaCreditoInput } from "../../domain/entities";
import { NOTAS_CREDITO_KEY } from "../../domain/query-keys";

const ERROR_GENERICO = "NO SE PUDO COMPLETAR LA OPERACIÓN. INTÉNTELO DE NUEVO.";

/** Mensaje del backend (en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorNc(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle de la nota de crédito (drawer). Deshabilitado mientras no hay nota abierta. */
export function useDetalleNc(id: number | null) {
  return useQuery({
    queryKey: [NOTAS_CREDITO_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("NOTA DE CRÉDITO NO SELECCIONADA");
      return notasCreditoProveedorApi.obtenerNc(id);
    },
    enabled: id !== null,
  });
}

/** Compra con sus líneas y cuotas. Se usa en el formulario y en la reasignación. */
export function useCompraNc(id: number | null) {
  return useQuery({
    queryKey: [NOTAS_CREDITO_KEY, "compra", id],
    queryFn: () => {
      if (id === null) throw new Error("COMPRA NO SELECCIONADA");
      return notasCreditoProveedorApi.obtenerCompra(id);
    },
    enabled: id !== null,
  });
}

/** Acciones de la nota de crédito. Cada mutación refresca listado, detalle, compras y auditoría. */
export function useAccionesNc() {
  const queryClient = useQueryClient();

  function invalidar() {
    return queryClient.invalidateQueries({ queryKey: [NOTAS_CREDITO_KEY] });
  }

  const guardar = useMutation({
    mutationFn: (args: { id: number | null; input: NotaCreditoInput }) =>
      args.id === null ? notasCreditoProveedorApi.crearNc(args.input) : notasCreditoProveedorApi.actualizarNc(args.id, args.input),
    onSuccess: () => invalidar(),
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => notasCreditoProveedorApi.eliminarNc(id),
    onSuccess: () => invalidar(),
  });

  const procesar = useMutation({
    mutationFn: (id: number) => notasCreditoProveedorApi.procesarNc(id),
    onSuccess: () => invalidar(),
  });

  const reasignar = useMutation({
    mutationFn: (args: { id: number; asignaciones: AsignacionNc[] }) => notasCreditoProveedorApi.reasignarNc(args.id, args.asignaciones),
    onSuccess: () => invalidar(),
  });

  const anular = useMutation({
    mutationFn: (args: { id: number; motivo: string }) => notasCreditoProveedorApi.anularNc(args.id, args.motivo),
    onSuccess: () => invalidar(),
  });

  return { guardar, eliminar, procesar, reasignar, anular };
}
