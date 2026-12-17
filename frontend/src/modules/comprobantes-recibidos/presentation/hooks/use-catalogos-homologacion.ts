"use client";

import { useQuery } from "@tanstack/react-query";
import type { SimpleSelectOption } from "@/shared/components/simple-select";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";

/** Categorías de inventario activas como opciones de selector (categoría obligatoria del producto nuevo). */
export function useCategoriasOpciones() {
  const categorias = useQuery({
    queryKey: [COMPROBANTES_KEY, "categorias"],
    queryFn: () => comprobantesApi.listarCategorias(),
  });
  const opciones: SimpleSelectOption<number>[] = (categorias.data ?? []).map((categoria) => ({
    value: categoria.id,
    label: categoria.nombre.toUpperCase(),
  }));
  return { ...categorias, opciones };
}
