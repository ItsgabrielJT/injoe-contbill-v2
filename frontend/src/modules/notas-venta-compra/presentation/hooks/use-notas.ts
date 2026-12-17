"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { notasVentaCompraApi } from "../../infrastructure/notas-venta-compra-api";
import type { DetallesNotaInput, LineaIngresoNota, NotaInput, ProcesarNotaInput } from "../../domain/entities";
import { NOTAS_KEY } from "../../domain/query-keys";

const ERROR_GENERICO = "No se pudo completar la operación. inténtelo de nuevo.";

/** Mensaje del backend (en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorNota(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle de la nota (drawer). Deshabilitado mientras no hay nota abierta. */
export function useDetalleNota(id: number | null) {
  return useQuery({
    queryKey: [NOTAS_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("NOTA NO SELECCIONADA");
      return notasVentaCompraApi.obtenerNota(id);
    },
    enabled: id !== null,
  });
}

/** Acciones de la nota. Cada mutación refresca listado, detalle, cartera y auditoría de notas. */
export function useAccionesNota() {
  const queryClient = useQueryClient();

  function invalidar() {
    return queryClient.invalidateQueries({ queryKey: [NOTAS_KEY] });
  }

  const guardar = useMutation({
    mutationFn: (args: { id: number | null; input: NotaInput }) =>
      args.id === null ? notasVentaCompraApi.crearNota(args.input) : notasVentaCompraApi.actualizarNota(args.id, args.input),
    onSuccess: () => invalidar(),
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => notasVentaCompraApi.eliminarNota(id),
    onSuccess: () => invalidar(),
  });

  const procesar = useMutation({
    mutationFn: (args: { id: number; datos: ProcesarNotaInput }) => notasVentaCompraApi.procesarNota(args.id, args.datos),
    onSuccess: () => invalidar(),
  });

  const editarDetalles = useMutation({
    mutationFn: (args: { id: number; datos: DetallesNotaInput }) => notasVentaCompraApi.actualizarDetalles(args.id, args.datos),
    onSuccess: () => invalidar(),
  });

  const ingresarStock = useMutation({
    mutationFn: (args: { id: number; lineas: LineaIngresoNota[] }) => notasVentaCompraApi.ingresarStock(args.id, args.lineas),
    onSuccess: () => invalidar(),
  });

  const anular = useMutation({
    mutationFn: (args: { id: number; motivo: string }) => notasVentaCompraApi.anularNota(args.id, args.motivo),
    onSuccess: () => invalidar(),
  });

  return { guardar, eliminar, procesar, editarDetalles, ingresarStock, anular };
}
