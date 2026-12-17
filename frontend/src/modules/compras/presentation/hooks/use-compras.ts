"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { comprasApi } from "../../infrastructure/compras-api";
import type { CompraInput, DetallesCompraInput, LineaIngresoCompra, ProcesarCompraInput } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";

const ERROR_GENERICO = "No se pudo completar la operación. inténtelo de nuevo.";

/** Mensaje del backend (en MAYÚSCULAS) o genérico si el error no viene de la API. */
export function mensajeErrorCompra(error: unknown): string {
  const texto = isApiError(error) ? error.message : ERROR_GENERICO;
  return aMayusculas(texto) ?? ERROR_GENERICO;
}

/** Detalle de la compra (drawer). Deshabilitado mientras no hay compra abierta. */
export function useDetalleCompra(id: number | null) {
  return useQuery({
    queryKey: [COMPRAS_KEY, "detalle", id],
    queryFn: () => {
      if (id === null) throw new Error("COMPRA NO SELECCIONADA");
      return comprasApi.obtenerCompra(id);
    },
    enabled: id !== null,
  });
}

/** Defaults del proveedor elegido (dirección y retenciones). Sin caché: cada elección pide datos frescos. */
export function useDefaultsProveedorCompra(proveedorId: number | null) {
  return useQuery({
    queryKey: [COMPRAS_KEY, "defaults-proveedor", proveedorId],
    queryFn: () => {
      if (proveedorId === null) throw new Error("PROVEEDOR NO SELECCIONADO");
      return comprasApi.obtenerDefaultsProveedor(proveedorId);
    },
    enabled: proveedorId !== null,
    staleTime: 0,
  });
}

/** Acciones de compra. Cada mutación refresca listado, detalle, cartera y auditoría de compras. */
export function useAccionesCompra() {
  const queryClient = useQueryClient();

  function invalidar() {
    return queryClient.invalidateQueries({ queryKey: [COMPRAS_KEY] });
  }

  const guardar = useMutation({
    mutationFn: (args: { id: number | null; input: CompraInput }) =>
      args.id === null ? comprasApi.crearCompra(args.input) : comprasApi.actualizarCompra(args.id, args.input),
    onSuccess: () => invalidar(),
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => comprasApi.eliminarCompra(id),
    onSuccess: () => invalidar(),
  });

  const procesar = useMutation({
    mutationFn: (args: { id: number; datos: ProcesarCompraInput }) => comprasApi.procesarCompra(args.id, args.datos),
    onSuccess: () => invalidar(),
  });

  const ingresarStock = useMutation({
    mutationFn: (args: { id: number; lineas: LineaIngresoCompra[] }) => comprasApi.ingresarStock(args.id, args.lineas),
    onSuccess: () => invalidar(),
  });

  const editarDetalles = useMutation({
    mutationFn: (args: { id: number; datos: DetallesCompraInput }) =>
      comprasApi.actualizarDetalles(args.id, {
        notas: args.datos.notas,
        numeroAutorizacion: args.datos.numeroAutorizacion,
        fechaAutorizacionSri: args.datos.fechaAutorizacionSri,
        sustentoTributarioId: args.datos.sustentoTributarioId,
        retencionesIds: args.datos.retencionesIds,
      }),
    onSuccess: () => invalidar(),
  });

  const anular = useMutation({
    mutationFn: (args: { id: number; motivo: string }) => comprasApi.anularCompra(args.id, args.motivo),
    onSuccess: () => invalidar(),
  });

  return { guardar, eliminar, procesar, ingresarStock, editarDetalles, anular };
}
