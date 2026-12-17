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
import type { ConsultaNc, EstadoNc, FilaNc, ProveedorOpcionNc, TipoNc, TotalesNc } from "../../domain/entities";
import { ESTADO_NC_OPCIONES, TIPO_NC_OPCIONES, estadoNcInfo, tipoNcLabel } from "../../domain/status";
import { NOTAS_CREDITO_KEY } from "../../domain/query-keys";
import { NOTAS_CREDITO_EXPORTAR_ENDPOINT, notasCreditoProveedorApi } from "../../infrastructure/notas-credito-proveedor-api";

const TEXTO_VACIO = "—";

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoNc | undefined {
  return ESTADO_NC_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

function parseTipo(valor: string | number | undefined): TipoNc | undefined {
  return TIPO_NC_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaNc {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    estado: parseEstado(params.estado),
    tipo: parseTipo(params.tipo),
    proveedorId: parseEntero(params.proveedor_id),
    emisionDesde: parseTexto(params.emision_desde),
    emisionHasta: parseTexto(params.emision_hasta),
  };
}

const proveedorFilter: AsyncSelectFilterDef<ProveedorOpcionNc> = {
  type: "async-select",
  key: "proveedor_id",
  label: "PROVEEDOR",
  fetcher: (search) => notasCreditoProveedorApi.buscarProveedores(search),
  getValue: (proveedor) => proveedor.id,
  getLabel: (proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`,
  queryKey: [NOTAS_CREDITO_KEY, "filtro-proveedores"],
  placeholder: "BUSCAR PROVEEDOR (3+ CARACTERES)…",
};

const FILTROS: FilterDef[] = [
  { type: "select", key: "estado", label: "ESTADO", options: ESTADO_NC_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { type: "select", key: "tipo", label: "TIPO N/C", options: TIPO_NC_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  proveedorFilter,
  { type: "date", key: "emision_desde", label: "EMISIÓN DESDE" },
  { type: "date", key: "emision_hasta", label: "EMISIÓN HASTA" },
];

/** Campos del filtro avanzado: claves = lista blanca del backend de notas de crédito. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "NÚM. N/C PROVEEDOR", type: "text" },
  { key: "proveedor", label: "PROVEEDOR", type: "text" },
  { key: "identificacion", label: "IDENTIFICACIÓN", type: "text" },
  { key: "fecha_emision", label: "FECHA EMISIÓN", type: "date" },
  { key: "fecha_autorizacion", label: "FECHA AUTORIZA SRI", type: "date" },
  { key: "tipo", label: "TIPO N/C", type: "enum", options: TIPO_NC_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "subtotal", label: "SUBTOTAL", type: "number" },
  { key: "iva", label: "I.V.A.", type: "number" },
  { key: "total", label: "TOTAL", type: "number" },
  { key: "aplicado", label: "APLICADO", type: "number" },
  { key: "por_aplicar", label: "POR APLICAR", type: "number" },
  { key: "estado", label: "ESTADO", type: "enum", options: ESTADO_NC_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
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

function pieCuenta(clave: keyof TotalesNc) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

interface NotasCreditoTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVA N/C). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: FilaNc) => void;
  onEditar: (fila: FilaNc) => void;
  onEliminar: (fila: FilaNc) => void;
}

/** Columnas de NOTAS DE CRÉDITO PROVEEDOR en el orden de la spec. Las columnas de dinero tienen pie de totales. */
function columnasNc(
  onAbrir: (fila: FilaNc) => void,
  onEditar: (fila: FilaNc) => void,
  onEliminar: (fila: FilaNc) => void,
): DataTableColumn<FilaNc>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numero,
      header: "NÚM. N/C PROVEEDOR",
      meta: { label: "NÚM. N/C PROVEEDOR", exportKey: "numero", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">TOTALES</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.numero}</span>,
    },
    {
      id: "compra",
      accessorFn: (row) => row.compraNumero ?? "",
      header: "COMPRA",
      enableSorting: false,
      meta: { label: "COMPRA", exportKey: "compra" },
      cell: ({ row }) => celdaTexto(row.original.compraNumero),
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
      id: "fecha_emision",
      accessorFn: (row) => row.fechaEmision,
      header: "FECHA EMISIÓN",
      meta: { label: "FECHA EMISIÓN", exportKey: "fecha_emision" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaEmision) || TEXTO_VACIO}</span>,
    },
    {
      id: "autorizacion",
      accessorFn: (row) => row.numeroAutorizacion ?? "",
      header: "NÚM. AUTORIZACIÓN",
      enableSorting: false,
      meta: { label: "NÚM. AUTORIZACIÓN", exportKey: "autorizacion" },
      cell: ({ row }) => celdaTexto(row.original.numeroAutorizacion),
    },
    {
      id: "tipo",
      accessorFn: (row) => row.tipo,
      header: "TIPO N/C",
      enableSorting: false,
      meta: { label: "TIPO N/C", exportKey: "tipo" },
      cell: ({ row }) => celdaTexto(tipoNcLabel(row.original.tipo)),
    },
    {
      id: "motivo",
      accessorFn: (row) => row.motivo ?? "",
      header: "MOTIVO",
      enableSorting: false,
      meta: { label: "MOTIVO", exportKey: "motivo" },
      cell: ({ row }) => celdaTexto(row.original.motivo),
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
      id: "iva",
      accessorFn: (row) => row.iva,
      header: "I.V.A.",
      enableSorting: false,
      meta: { label: "I.V.A.", exportKey: "iva", footer: pieCuenta("iva") },
      cell: ({ row }) => celdaMonto(row.original.iva),
    },
    {
      id: "total",
      accessorFn: (row) => row.total,
      header: "TOTAL",
      meta: { label: "TOTAL", exportKey: "total", footer: pieCuenta("total") },
      cell: ({ row }) => celdaMonto(row.original.total),
    },
    {
      id: "aplicado",
      accessorFn: (row) => row.aplicado,
      header: "APLICADO",
      enableSorting: false,
      meta: { label: "APLICADO", exportKey: "aplicado", footer: pieCuenta("aplicado") },
      cell: ({ row }) => celdaMonto(row.original.aplicado),
    },
    {
      id: "por_aplicar",
      accessorFn: (row) => row.porAplicar,
      header: "POR APLICAR",
      enableSorting: false,
      meta: { label: "POR APLICAR", exportKey: "por_aplicar", footer: pieCuenta("porAplicar") },
      cell: ({ row }) => celdaMonto(row.original.porAplicar),
    },
    {
      id: "estado",
      accessorFn: (row) => row.estado,
      header: "ESTADO",
      meta: { label: "ESTADO", exportKey: "estado" },
      cell: ({ row }) => {
        const info = estadoNcInfo(row.original.estado);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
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

/** Pestaña LISTADO de notas de crédito de proveedor: filtros, filtro avanzado, orden, columnas, export y pie de totales. */
export function NotasCreditoTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<NotasCreditoTableSectionProps>) {
  const columnas = columnasNc(onAbrir, onEditar, onEliminar);

  const obtenerNc = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaNc>> => {
      const listado = await notasCreditoProveedorApi.listarNc(aConsulta(params));
      return {
        items: listado.items,
        total: listado.total,
        page: listado.page,
        size: listado.size,
        summary: { ...listado.totales },
      };
    },
    [],
  );

  return (
    <DataTable<FilaNc>
      tableId="notas-credito-proveedor-listado"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[NOTAS_CREDITO_KEY, "listado"]}
      fetcher={obtenerNc}
      exportConfig={{ endpoint: NOTAS_CREDITO_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="BUSCAR POR NÚMERO, PROVEEDOR O AUTORIZACIÓN"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="SIN NOTAS DE CRÉDITO"
      emptyDescription="NO HAY NOTAS DE CRÉDITO QUE COINCIDAN CON LA BÚSQUEDA O LOS FILTROS."
    />
  );
}

