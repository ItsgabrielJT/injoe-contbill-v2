"use client";

import { useCallback } from "react";
import { DataTable, type DataTableColumn, type DataTableQueryParams, type FilterDef, type PageResult } from "@/shared/components/data-table";
import { formatearFechaHora } from "@/shared/lib/formato";
import type { EventoComprobante } from "../../domain/entities";
import { ACCION_LABELS } from "../../domain/labels";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";

const FILTROS: FilterDef[] = [
  { type: "date", key: "fecha_desde", label: "Fecha desde" },
  { type: "date", key: "fecha_hasta", label: "Fecha hasta" },
];

const TEXTO_VACIO = "—";

function jsonTexto(valor: unknown): string {
  if (valor === null || valor === undefined) return TEXTO_VACIO;
  return JSON.stringify(valor);
}

function textoParam(valor: DataTableQueryParams[string]): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

const COLUMNAS: DataTableColumn<EventoComprobante>[] = [
  {
    id: "accion",
    accessorFn: (row) => ACCION_LABELS[row.accion] ?? row.accion,
    header: "ACCIÓN",
    enableSorting: false,
    meta: { label: "ACCIÓN", hideable: false },
    cell: ({ row }) => <span className="whitespace-nowrap">{ACCION_LABELS[row.original.accion] ?? row.original.accion}</span>,
  },
  {
    id: "comprobante",
    accessorFn: (row) => row.numeroAutorizacion ?? TEXTO_VACIO,
    header: "COMPROBANTE",
    enableSorting: false,
    meta: { label: "COMPROBANTE" },
    cell: ({ row }) => <span className="break-all">{row.original.numeroAutorizacion ?? TEXTO_VACIO}</span>,
  },
  {
    id: "usuario",
    accessorFn: (row) => row.usuarioNombre ?? TEXTO_VACIO,
    header: "USUARIO",
    enableSorting: false,
    meta: { label: "USUARIO" },
    cell: ({ row }) => <span className="uppercase">{row.original.usuarioNombre ?? TEXTO_VACIO}</span>,
  },
  {
    id: "fecha",
    accessorFn: (row) => formatearFechaHora(row.creadoEn),
    header: "FECHA",
    enableSorting: false,
    meta: { label: "FECHA" },
    cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.creadoEn) || TEXTO_VACIO}</span>,
  },
  {
    id: "valores_anteriores",
    accessorFn: (row) => jsonTexto(row.valoresAnteriores),
    header: "VALORES ANTERIORES",
    enableSorting: false,
    meta: { label: "VALORES ANTERIORES" },
    cell: ({ row }) => (
      <span className="block max-w-72 truncate" title={jsonTexto(row.original.valoresAnteriores)}>
        {jsonTexto(row.original.valoresAnteriores)}
      </span>
    ),
  },
  {
    id: "valores_nuevos",
    accessorFn: (row) => jsonTexto(row.valoresNuevos),
    header: "VALORES NUEVOS",
    enableSorting: false,
    meta: { label: "VALORES NUEVOS" },
    cell: ({ row }) => (
      <span className="block max-w-72 truncate" title={jsonTexto(row.original.valoresNuevos)}>
        {jsonTexto(row.original.valoresNuevos)}
      </span>
    ),
  },
];

/** Auditoría de comprobantes recibidos: quién cargó, homologó, eliminó o envió, filtrable por fecha. */
export function ComprobantesAuditoriaSection() {
  const obtenerEventos = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<EventoComprobante>> => {
      const listado = await comprobantesApi.listarEventos({
        page: params.page,
        size: params.size,
        fechaDesde: textoParam(params.fecha_desde),
        fechaHasta: textoParam(params.fecha_hasta),
      });
      return { items: listado.items, total: listado.total, page: listado.page, size: listado.size };
    },
    [],
  );

  return (
    <DataTable<EventoComprobante>
      tableId="comprobantes-recibidos-auditoria"
      urlPrefix="cra_"
      columns={COLUMNAS}
      filters={FILTROS}
      queryKey={[COMPROBANTES_KEY, "eventos"]}
      fetcher={obtenerEventos}
      getRowId={(row) => String(row.id)}
      hideSearch
      emptyTitle="Sin registros de auditoría"
    />
  );
}
