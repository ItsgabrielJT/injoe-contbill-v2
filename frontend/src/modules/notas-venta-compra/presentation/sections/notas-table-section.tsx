"use client";

import { EyeIcon, PencilIcon, Trash2Icon } from "lucide-react";
import { useCallback, type ReactNode } from "react";
import {
  DataTable,
  RowActions,
  type AsyncSelectFilterDef,
  type DataTableColumn,
  type DataTableQueryParams,
  type FilterDef,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type { ConsultaNotas, EstadoNota, FilaNota, ProveedorOpcionNota, TotalesNotas } from "../../domain/entities";
import { ESTADO_NOTA_OPCIONES, estadoNotaInfo, stockInfo } from "../../domain/status";
import { NOTAS_KEY } from "../../domain/query-keys";
import { NOTAS_EXPORTAR_ENDPOINT, notasVentaCompraApi } from "../../infrastructure/notas-venta-compra-api";

const TEXTO_VACIO = "—";

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoNota | undefined {
  return ESTADO_NOTA_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaNotas {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    estado: parseEstado(params.estado),
    proveedorId: parseEntero(params.proveedor_id),
    emisionDesde: parseTexto(params.emision_desde),
    emisionHasta: parseTexto(params.emision_hasta),
  };
}

const proveedorFilter: AsyncSelectFilterDef<ProveedorOpcionNota> = {
  type: "async-select",
  key: "proveedor_id",
  label: "PROVEEDOR",
  fetcher: (search) => notasVentaCompraApi.buscarProveedores(search),
  getValue: (proveedor) => proveedor.id,
  getLabel: (proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`,
  queryKey: [NOTAS_KEY, "filtro-proveedores"],
  placeholder: "BUSCAR PROVEEDOR (3+ CARACTERES)…",
};

const FILTROS: FilterDef[] = [
  { type: "select", key: "estado", label: "ESTADO", options: ESTADO_NOTA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  proveedorFilter,
  { type: "date", key: "emision_desde", label: "EMISIÓN DESDE" },
  { type: "date", key: "emision_hasta", label: "EMISIÓN HASTA" },
];

/** Campos del filtro avanzado: claves = lista blanca del backend de notas de venta en compras. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "NÚMERO", type: "text" },
  { key: "proveedor", label: "PROVEEDOR", type: "text" },
  { key: "identificacion", label: "IDENTIFICACIÓN", type: "text" },
  { key: "fecha_emision", label: "FECHA EMISIÓN", type: "date" },
  { key: "fecha_autorizacion", label: "FECHA AUTORIZA SRI", type: "date" },
  { key: "subtotal", label: "SUBTOTAL", type: "number" },
  { key: "descuento", label: "DESCUENTO", type: "number" },
  { key: "total", label: "TOTAL", type: "number" },
  { key: "pagado", label: "PAGADO", type: "number" },
  { key: "saldo", label: "SALDO", type: "number" },
  { key: "stock", label: "STOCK", type: "text" },
  { key: "estado", label: "ESTADO", type: "enum", options: ESTADO_NOTA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
];

function pieMonto(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearDinero(valor ?? 0)}</span>;
}

function celdaMonto(valor: number) {
  return <span className="block text-right tabular-nums whitespace-nowrap">{formatearDinero(valor)}</span>;
}

function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap uppercase">{valor ? valor : TEXTO_VACIO}</span>;
}

/** Totales para el pie de la tabla. El descuento solo entra si el backend lo informa. */
function resumenNotas(totales: TotalesNotas): Record<string, number> {
  const resumen: Record<string, number> = {
    subtotal: totales.subtotal,
    imponible: totales.imponible,
    imponible0: totales.imponible0,
    iva: totales.iva,
    total: totales.total,
    pagado: totales.pagado,
    saldo: totales.saldo,
  };
  if (totales.descuento !== undefined) resumen.descuento = totales.descuento;
  return resumen;
}

function pieCuenta(clave: keyof TotalesNotas) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

interface NotasTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVA NOTA). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: FilaNota) => void;
  onEditar: (fila: FilaNota) => void;
  onEliminar: (fila: FilaNota) => void;
}

/** Columnas de NOTAS DE VENTA COMPRAS en el orden de la spec. Las columnas de dinero tienen pie de totales. */
function columnasNotas(
  onAbrir: (fila: FilaNota) => void,
  onEditar: (fila: FilaNota) => void,
  onEliminar: (fila: FilaNota) => void,
): DataTableColumn<FilaNota>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numeroNota,
      header: "NÚMERO",
      meta: { label: "NÚMERO", exportKey: "numero_nota", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">TOTALES</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.numeroNota}</span>,
    },
    {
      id: "fecha_emision",
      accessorFn: (row) => row.fechaEmision,
      header: "FECHA EMISIÓN",
      meta: { label: "FECHA EMISIÓN", exportKey: "fecha_emision" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaEmision) || TEXTO_VACIO}</span>,
    },
    {
      id: "fecha_vencimiento",
      accessorFn: (row) => row.fechaVencimiento ?? "",
      header: "FECHA VENC.",
      enableSorting: false,
      meta: { label: "FECHA VENC.", exportKey: "fecha_vencimiento" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaVencimiento) || TEXTO_VACIO}</span>,
    },
    {
      id: "proveedor",
      accessorFn: (row) => row.proveedorNombre,
      header: "PROVEEDOR",
      enableSorting: false,
      meta: { label: "PROVEEDOR", exportKey: "proveedor" },
      cell: ({ row }) => celdaTexto(row.original.proveedorNombre),
    },
    {
      id: "autorizacion",
      accessorFn: (row) => row.numeroAutorizacion ?? "",
      header: "AUTORIZACIÓN",
      enableSorting: false,
      meta: { label: "AUTORIZACIÓN", exportKey: "autorizacion" },
      cell: ({ row }) => celdaTexto(row.original.numeroAutorizacion),
    },
    {
      id: "subtotal",
      accessorFn: (row) => row.subtotal,
      header: "SUBTOTAL",
      enableSorting: false,
      meta: { label: "SUBTOTAL", exportKey: "subtotal", footer: pieCuenta("subtotal") },
      cell: ({ row }) => celdaMonto(row.original.subtotal),
    },
    {
      id: "descuento",
      accessorFn: (row) => row.descuento,
      header: "DESCUENTO",
      enableSorting: false,
      meta: {
        label: "DESCUENTO",
        exportKey: "descuento",
        footer: (summary: Record<string, number> | undefined) => (summary?.descuento === undefined ? null : pieMonto(summary.descuento)),
      },
      cell: ({ row }) => celdaMonto(row.original.descuento),
    },
    {
      id: "total",
      accessorFn: (row) => row.total,
      header: "TOTAL",
      meta: { label: "TOTAL", exportKey: "total", footer: pieCuenta("total") },
      cell: ({ row }) => celdaMonto(row.original.total),
    },
    {
      id: "saldo",
      accessorFn: (row) => row.saldo,
      header: "SALDO",
      enableSorting: false,
      meta: { label: "SALDO", exportKey: "saldo", footer: pieCuenta("saldo") },
      cell: ({ row }) => celdaMonto(row.original.saldo),
    },
    {
      id: "estado",
      accessorFn: (row) => row.estado,
      header: "ESTADO",
      meta: { label: "ESTADO", exportKey: "estado" },
      cell: ({ row }) => {
        const info = estadoNotaInfo(row.original.estado);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
      },
    },
    {
      id: "stock",
      accessorFn: (row) => row.stock,
      header: "STOCK",
      enableSorting: false,
      meta: { label: "STOCK", exportKey: "stock" },
      cell: ({ row }) => {
        const info = stockInfo(row.original.stock);
        return info ? <DocumentStatusChip tone={info.tone} label={info.label} /> : <span>{TEXTO_VACIO}</span>;
      },
    },
    {
      id: "acciones",
      header: "ACCIONES",
      enableSorting: false,
      meta: { label: "ACCIONES", hideable: false, exportable: false },
      cell: ({ row }) => {
        const borrador = row.original.estado === "BORRADOR";
        return (
          <div onClick={(event) => event.stopPropagation()}>
            <RowActions
              actions={[
                { label: "VER", icon: EyeIcon, onClick: () => onAbrir(row.original) },
                ...(borrador
                  ? [
                      { label: "EDITAR", icon: PencilIcon, onClick: () => onEditar(row.original) },
                      { label: "ELIMINAR", icon: Trash2Icon, tone: "danger" as const, onClick: () => onEliminar(row.original) },
                    ]
                  : []),
              ]}
            />
          </div>
        );
      },
    },
  ];
}

/** Pestaña LISTADO de notas de venta en compras: filtros, filtro avanzado, orden, columnas, export y pie de totales. */
export function NotasTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<NotasTableSectionProps>) {
  const columnas = columnasNotas(onAbrir, onEditar, onEliminar);

  const obtenerNotas = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaNota>> => {
      const listado = await notasVentaCompraApi.listarNotas(aConsulta(params));
      return {
        items: listado.items,
        total: listado.total,
        page: listado.page,
        size: listado.size,
        summary: resumenNotas(listado.totales),
      };
    },
    [],
  );

  return (
    <DataTable<FilaNota>
      tableId="notas-venta-compra-listado"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[NOTAS_KEY, "listado"]}
      fetcher={obtenerNotas}
      exportConfig={{ endpoint: NOTAS_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="BUSCAR POR NÚMERO, PROVEEDOR O AUTORIZACIÓN"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="SIN NOTAS DE VENTA EN COMPRAS"
      emptyDescription="NO HAY NOTAS QUE COINCIDAN CON LA BÚSQUEDA O LOS FILTROS."
    />
  );
}
