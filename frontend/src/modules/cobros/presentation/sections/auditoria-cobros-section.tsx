"use client";

import { useCallback } from "react";
import { DataTable, type DataTableColumn, type DataTableQueryParams, type PageResult } from "@/shared/components/data-table";
import { formatearFechaHora } from "@/shared/lib/formato";
import type { FilaAuditoriaCobro } from "../../domain/entities";
import { COBROS_KEY } from "../../domain/query-keys";
import { cobrosApi } from "../../infrastructure/cobros-api";

const TEXTO_VACIO = "—";

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

const COLUMNAS: DataTableColumn<FilaAuditoriaCobro>[] = [
  {
    id: "numero",
    accessorFn: (row) => row.numero,
    header: "NÚMERO",
    enableSorting: false,
    meta: { label: "NÚMERO", hideable: false },
    cell: ({ row }) => <span className="whitespace-nowrap tabular-nums">{String(row.original.numero).padStart(9, "0")}</span>,
  },
  {
    id: "creado_por",
    accessorFn: (row) => row.creadoPor ?? "",
    header: "CREADO POR",
    enableSorting: false,
    meta: { label: "CREADO POR" },
    cell: ({ row }) => textoOpcional(row.original.creadoPor),
  },
  {
    id: "creado_en",
    accessorFn: (row) => formatearFechaHora(row.creadoEn),
    header: "CREADO EN",
    enableSorting: false,
    meta: { label: "CREADO EN" },
    cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.creadoEn) || TEXTO_VACIO}</span>,
  },
  {
    id: "actualizado_por",
    accessorFn: (row) => row.actualizadoPor ?? "",
    header: "ACTUALIZADO POR",
    enableSorting: false,
    meta: { label: "ACTUALIZADO POR" },
    cell: ({ row }) => textoOpcional(row.original.actualizadoPor),
  },
  {
    id: "actualizado_en",
    accessorFn: (row) => formatearFechaHora(row.actualizadoEn),
    header: "ACTUALIZADO EN",
    enableSorting: false,
    meta: { label: "ACTUALIZADO EN" },
    cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.actualizadoEn) || TEXTO_VACIO}</span>,
  },
  {
    id: "eliminado_por",
    accessorFn: (row) => row.eliminadoPor ?? "",
    header: "ELIMINADO POR",
    enableSorting: false,
    meta: { label: "ELIMINADO POR" },
    cell: ({ row }) => textoOpcional(row.original.eliminadoPor),
  },
  {
    id: "eliminado_en",
    accessorFn: (row) => formatearFechaHora(row.eliminadoEn),
    header: "ELIMINADO EN",
    enableSorting: false,
    meta: { label: "ELIMINADO EN" },
    cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.eliminadoEn) || TEXTO_VACIO}</span>,
  },
];

/** Pestaña AUDITORÍA de cobros: creación, actualización y eliminación. Incluye eliminados. */
export function AuditoriaCobrosSection() {
  const obtenerAuditoria = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaAuditoriaCobro>> => {
      const listado = await cobrosApi.listarAuditoria({ page: params.page, size: params.size, search: params.search });
      return { items: listado.items, total: listado.total, page: listado.page, size: listado.size };
    },
    [],
  );

  return (
    <DataTable<FilaAuditoriaCobro>
      tableId="cobros-auditoria"
      urlPrefix="aud_"
      columns={COLUMNAS}
      queryKey={[COBROS_KEY, "auditoria"]}
      fetcher={obtenerAuditoria}
      getRowId={(row) => `${row.cobroId}`}
      uppercaseSearch
      searchPlaceholder="BUSCAR POR NÚMERO"
      emptyTitle="SIN REGISTROS DE AUDITORÍA"
    />
  );
}
