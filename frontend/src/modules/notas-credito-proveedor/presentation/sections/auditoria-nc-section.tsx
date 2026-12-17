"use client";

import { useCallback } from "react";
import { DataTable, type DataTableColumn, type DataTableQueryParams, type PageResult } from "@/shared/components/data-table";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { formatearFechaHora } from "@/shared/lib/formato";
import type { FilaAuditoriaNc } from "../../domain/entities";
import { NOTAS_CREDITO_KEY } from "../../domain/query-keys";
import { estadoNcInfo } from "../../domain/status";
import { notasCreditoProveedorApi } from "../../infrastructure/notas-credito-proveedor-api";

const TEXTO_VACIO = "—";

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

const COLUMNAS: DataTableColumn<FilaAuditoriaNc>[] = [
  {
    id: "numero",
    accessorFn: (row) => row.numero,
    header: "NÚM. N/C PROVEEDOR",
    enableSorting: false,
    meta: { label: "NÚM. N/C PROVEEDOR", hideable: false },
    cell: ({ row }) => <span className="whitespace-nowrap">{row.original.numero}</span>,
  },
  {
    id: "estado",
    accessorFn: (row) => row.estado,
    header: "ESTADO",
    enableSorting: false,
    meta: { label: "ESTADO" },
    cell: ({ row }) => {
      const info = estadoNcInfo(row.original.estado);
      return <DocumentStatusChip tone={info.tone} label={info.label} />;
    },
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

/** Pestaña AUDITORÍA de notas de crédito de proveedor: creación, actualización y eliminación. Incluye eliminadas. */
export function AuditoriaNotasCreditoSection() {
  const obtenerAuditoria = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaAuditoriaNc>> => {
      const listado = await notasCreditoProveedorApi.listarAuditoria({ page: params.page, size: params.size, search: params.search });
      return { items: listado.items, total: listado.total, page: listado.page, size: listado.size };
    },
    [],
  );

  return (
    <DataTable<FilaAuditoriaNc>
      tableId="notas-credito-proveedor-auditoria"
      urlPrefix="aud_"
      columns={COLUMNAS}
      queryKey={[NOTAS_CREDITO_KEY, "auditoria"]}
      fetcher={obtenerAuditoria}
      getRowId={(row) => `${row.id}`}
      uppercaseSearch
      searchPlaceholder="Buscar por núm. N/C"
      emptyTitle="Sin registros de auditoría"
    />
  );
}
