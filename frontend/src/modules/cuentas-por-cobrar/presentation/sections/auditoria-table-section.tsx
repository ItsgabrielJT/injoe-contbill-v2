"use client";

import { useCallback } from "react";
import { DataTable, type DataTableColumn, type DataTableQueryParams, type PageResult } from "@/shared/components/data-table";
import { formatearFechaHora } from "@/shared/lib/formato";
import type { FilaAuditoriaCxc } from "../../domain/entities";
import { CXC_KEY } from "../../domain/query-keys";
import { cuentasPorCobrarApi } from "../../infrastructure/cuentas-por-cobrar-api";

const TEXTO_VACIO = "—";

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

const COLUMNAS: DataTableColumn<FilaAuditoriaCxc>[] = [
  {
    id: "numero_documento",
    accessorFn: (row) => row.numeroDocumento ?? "",
    header: "NÚMERO",
    enableSorting: false,
    meta: { label: "NÚMERO", hideable: false },
    cell: ({ row }) => <span className="whitespace-nowrap">{textoOpcional(row.original.numeroDocumento)}</span>,
  },
  {
    id: "tipo_documento",
    accessorFn: (row) => row.tipoDocumento,
    header: "TIPO DCTO.",
    enableSorting: false,
    meta: { label: "TIPO DCTO." },
  },
  {
    id: "numero_cuota",
    accessorFn: (row) => row.numeroCuota,
    header: "# CUOTA",
    enableSorting: false,
    meta: { label: "# CUOTA" },
    cell: ({ row }) => <span className="tabular-nums">{row.original.numeroCuota}</span>,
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

/** Pestaña AUDITORÍA: cuotas con sus campos de creación, actualización y eliminación. Incluye eliminadas. */
export function AuditoriaTableSection() {
  const obtenerAuditoria = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaAuditoriaCxc>> => {
      const listado = await cuentasPorCobrarApi.listarAuditoria({
        page: params.page,
        size: params.size,
        search: params.search,
      });
      return { items: listado.items, total: listado.total, page: listado.page, size: listado.size };
    },
    [],
  );

  return (
    <DataTable<FilaAuditoriaCxc>
      tableId="cuentas-por-cobrar-auditoria"
      urlPrefix="aud_"
      columns={COLUMNAS}
      queryKey={[CXC_KEY, "auditoria"]}
      fetcher={obtenerAuditoria}
      getRowId={(row) => `${row.cuotaId}`}
      uppercaseSearch
      searchPlaceholder="Buscar por número"
      emptyTitle="Sin registros de auditoría"
    />
  );
}
