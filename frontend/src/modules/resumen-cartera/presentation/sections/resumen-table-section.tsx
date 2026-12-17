"use client";

import { FileTextIcon } from "lucide-react";
import { useCallback } from "react";
import { AppButton } from "@/shared/components/app-button";
import {
  DataTable,
  type DataTableColumn,
  type DataTableQueryParams,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { formatearDinero } from "@/shared/lib/formato";
import type { ConsultaResumen, FilaResumen, TipoTercero } from "../../domain/entities";
import { RESUMEN_CARTERA_KEY } from "../../domain/query-keys";
import { resumenCarteraApi, resumenExportarEndpoint } from "../../infrastructure/resumen-cartera-api";

const TEXTO_VACIO = "—";

/** Campos del filtro avanzado: claves = lista blanca del backend (resumen_cartera). */
function camposAvanzados(tipo: TipoTercero): AdvancedFilterField[] {
  const campos: AdvancedFilterField[] = [
    { key: "nombre", label: "Nombre", type: "text" },
    { key: "identificacion", label: "Identificación", type: "text" },
    { key: "telefono", label: "Teléfono", type: "text" },
    { key: "correo", label: "E-mail", type: "text" },
    { key: "documentos", label: "# docs", type: "number" },
    { key: "cuotas", label: "# cuotas", type: "number" },
    { key: "total", label: "$ total", type: "number" },
    { key: "pagado", label: "$ pagado", type: "number" },
  ];
  if (tipo === "proveedores") {
    campos.push({ key: "retencion", label: "$ retención", type: "number" });
  }
  campos.push(
    { key: "saldo", label: "$ saldo", type: "number" },
    { key: "por_vencer", label: "Por vencer", type: "number" },
    { key: "vencido_1_30", label: "1-30", type: "number" },
    { key: "vencido_31_60", label: "31-60", type: "number" },
    { key: "vencido_61_90", label: "61-90", type: "number" },
    { key: "vencido_mas_90", label: "+90", type: "number" },
    { key: "tercero_id", label: "Cód.", type: "number" },
  );
  return campos;
}

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap">{textoOpcional(valor)}</span>;
}

function celdaMonto(valor: number) {
  return <span className="block text-right tabular-nums whitespace-nowrap">{formatearDinero(valor)}</span>;
}

function celdaConteo(valor: number) {
  return <span className="block text-right tabular-nums">{valor}</span>;
}

/** Pie de totales: monto del conjunto filtrado (no de la página). */
function pieMonto(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearDinero(valor ?? 0)}</span>;
}

/** Pie de totales para conteos. */
function pieConteo(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums">{valor ?? 0}</span>;
}

/** Columnas del resumen. Retención solo para proveedores (en clientes no aplica). */
function columnasResumen(tipo: TipoTercero, onVerEstado: (terceroId: number) => void): DataTableColumn<FilaResumen>[] {
  const columnas: DataTableColumn<FilaResumen>[] = [
    {
      id: "nombre",
      accessorFn: (row) => row.nombre,
      header: "NOMBRE",
      meta: {
        label: "Nombre",
        exportKey: "nombre",
        hideable: false,
        footer: () => <span className="font-semibold whitespace-nowrap">Totales</span>,
      },
      cell: ({ row }) => <span className="whitespace-nowrap uppercase">{row.original.nombre}</span>,
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.identificacion,
      header: "IDENTIFICACIÓN",
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.identificacion),
    },
    {
      id: "telefono",
      accessorFn: (row) => row.telefono ?? "",
      header: "TELÉFONO",
      meta: { label: "TELÉFONO", exportKey: "telefono" },
      cell: ({ row }) => celdaTexto(row.original.telefono),
    },
    {
      id: "correo",
      accessorFn: (row) => row.correo ?? "",
      header: "E-MAIL",
      meta: { label: "E-MAIL", exportKey: "correo" },
      cell: ({ row }) => celdaTexto(row.original.correo),
    },
    {
      id: "documentos",
      accessorFn: (row) => row.documentos,
      header: "# DOCS",
      meta: { label: "# DOCS", exportKey: "documentos", footer: (summary) => pieConteo(summary?.documentos) },
      cell: ({ row }) => celdaConteo(row.original.documentos),
    },
    {
      id: "cuotas",
      accessorFn: (row) => row.cuotas,
      header: "# CUOTAS",
      meta: { label: "# CUOTAS", exportKey: "cuotas", footer: (summary) => pieConteo(summary?.cuotas) },
      cell: ({ row }) => celdaConteo(row.original.cuotas),
    },
    {
      id: "total",
      accessorFn: (row) => row.total,
      header: "$ TOTAL",
      meta: { label: "$ TOTAL", exportKey: "total", footer: (summary) => pieMonto(summary?.total) },
      cell: ({ row }) => celdaMonto(row.original.total),
    },
    {
      id: "pagado",
      accessorFn: (row) => row.pagado,
      header: "$ PAGADO",
      meta: { label: "$ PAGADO", exportKey: "pagado", footer: (summary) => pieMonto(summary?.pagado) },
      cell: ({ row }) => celdaMonto(row.original.pagado),
    },
  ];

  if (tipo === "proveedores") {
    columnas.push({
      id: "retencion",
      accessorFn: (row) => row.retencion ?? 0,
      header: "$ RETENCIÓN",
      meta: { label: "$ RETENCIÓN", exportKey: "retencion", footer: (summary) => pieMonto(summary?.retencion) },
      cell: ({ row }) => celdaMonto(row.original.retencion ?? 0),
    });
  }

  columnas.push(
    {
      id: "saldo",
      accessorFn: (row) => row.saldo,
      header: "$ SALDO",
      meta: { label: "$ SALDO", exportKey: "saldo", footer: (summary) => pieMonto(summary?.saldo) },
      cell: ({ row }) => celdaMonto(row.original.saldo),
    },
    {
      id: "por_vencer",
      accessorFn: (row) => row.porVencer,
      header: "POR VENCER",
      meta: { label: "POR VENCER", exportKey: "por_vencer", footer: (summary) => pieMonto(summary?.por_vencer) },
      cell: ({ row }) => celdaMonto(row.original.porVencer),
    },
    {
      id: "vencido_1_30",
      accessorFn: (row) => row.vencido1_30,
      header: "1-30",
      meta: { label: "1-30", exportKey: "vencido_1_30", footer: (summary) => pieMonto(summary?.vencido_1_30) },
      cell: ({ row }) => celdaMonto(row.original.vencido1_30),
    },
    {
      id: "vencido_31_60",
      accessorFn: (row) => row.vencido31_60,
      header: "31-60",
      meta: { label: "31-60", exportKey: "vencido_31_60", footer: (summary) => pieMonto(summary?.vencido_31_60) },
      cell: ({ row }) => celdaMonto(row.original.vencido31_60),
    },
    {
      id: "vencido_61_90",
      accessorFn: (row) => row.vencido61_90,
      header: "61-90",
      meta: { label: "61-90", exportKey: "vencido_61_90", footer: (summary) => pieMonto(summary?.vencido_61_90) },
      cell: ({ row }) => celdaMonto(row.original.vencido61_90),
    },
    {
      id: "vencido_mas_90",
      accessorFn: (row) => row.vencidoMas90,
      header: "+90",
      meta: { label: "+90", exportKey: "vencido_mas_90", footer: (summary) => pieMonto(summary?.vencido_mas_90) },
      cell: ({ row }) => celdaMonto(row.original.vencidoMas90),
    },
    {
      id: "acciones",
      accessorFn: (row) => row.terceroId,
      header: "ACCIONES",
      enableSorting: false,
      meta: { label: "ACCIONES", hideable: false, exportable: false },
      cell: ({ row }) => (
        <AppButton
          type="button"
          size="sm"
          variant="outline"
          leftIcon={<FileTextIcon className="h-4 w-4" aria-hidden="true" />}
          onClick={(event) => {
            event.stopPropagation();
            onVerEstado(row.original.terceroId);
          }}
        >
          Estado de cuenta
        </AppButton>
      ),
    },
  );

  return columnas;
}

/** Pie de totales en la forma que lee `meta.footer` (claves = ids de columna). */
function resumenPie(totales: Record<string, number | null>): Record<string, number> {
  return Object.fromEntries(Object.entries(totales).map(([clave, valor]) => [clave, valor ?? 0]));
}

interface ResumenTableSectionProps {
  tipo: TipoTercero;
  fechaCorte: string;
  soloConSaldo: boolean;
  onVerEstado: (terceroId: number) => void;
}

/** Tabla del resumen de cartera: búsqueda, filtro avanzado, orden, columnas, export y pie de totales. */
export function ResumenTableSection({ tipo, fechaCorte, soloConSaldo, onVerEstado }: Readonly<ResumenTableSectionProps>) {
  const columnas = columnasResumen(tipo, onVerEstado);
  const abrirDesdeFila = useCallback((fila: FilaResumen) => onVerEstado(fila.terceroId), [onVerEstado]);

  const obtenerResumen = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaResumen>> => {
      const consulta: ConsultaResumen = {
        page: params.page,
        size: params.size,
        search: params.search,
        sort: params.sort,
        filters: typeof params.filters === "string" && params.filters !== "" ? params.filters : undefined,
        soloConSaldo,
        fechaCorte,
      };
      const listado = await resumenCarteraApi.listar(tipo, consulta);
      const { totales } = listado;
      return {
        items: listado.items,
        total: listado.total,
        page: listado.page,
        size: listado.size,
        summary: resumenPie({
          documentos: totales.documentos,
          cuotas: totales.cuotas,
          total: totales.total,
          pagado: totales.pagado,
          retencion: totales.retencion,
          saldo: totales.saldo,
          por_vencer: totales.porVencer,
          vencido_1_30: totales.vencido1_30,
          vencido_31_60: totales.vencido31_60,
          vencido_61_90: totales.vencido61_90,
          vencido_mas_90: totales.vencidoMas90,
        }),
      };
    },
    [tipo, soloConSaldo, fechaCorte],
  );

  return (
    <DataTable<FilaResumen>
      tableId={`resumen-cartera-${tipo}`}
      columns={columnas}
      advancedFilter={{ fields: camposAvanzados(tipo) }}
      queryKey={[RESUMEN_CARTERA_KEY, tipo, "listado"]}
      fetcher={obtenerResumen}
      extraParams={{ fecha_corte: fechaCorte, solo_con_saldo: soloConSaldo ? "true" : "false" }}
      exportConfig={{ endpoint: resumenExportarEndpoint(tipo), formatParam: "formato" }}
      getRowId={(row) => String(row.terceroId)}
      uppercaseSearch
      searchPlaceholder="Buscar por nombre, identificación o teléfono"
      onRowClick={abrirDesdeFila}
      emptyTitle="Sin saldos de cartera"
      emptyDescription="No hay terceros que coincidan con la búsqueda, los filtros o la fecha de corte."
    />
  );
}
