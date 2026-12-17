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
import { formatearDinero, formatearFecha, formatearFechaHora, formatearNumero } from "@/shared/lib/formato";
import type {
  ConsultaCompras,
  EstadoCompra,
  FilaCompra,
  ProveedorOpcion,
  TotalesCompras,
} from "../../domain/entities";
import { ESTADO_COMPRA_OPCIONES, estadoCompraInfo } from "../../domain/status";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { COMPRAS_EXPORTAR_ENDPOINT, comprasApi } from "../../infrastructure/compras-api";

const TEXTO_VACIO = "—";

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoCompra | undefined {
  return ESTADO_COMPRA_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaCompras {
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

const proveedorFilter: AsyncSelectFilterDef<ProveedorOpcion> = {
  type: "async-select",
  key: "proveedor_id",
  label: "PROVEEDOR",
  fetcher: (search) => comprasApi.buscarProveedores(search),
  getValue: (proveedor) => proveedor.id,
  getLabel: (proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`,
  queryKey: [COMPRAS_KEY, "filtro-proveedores"],
  placeholder: "BUSCAR PROVEEDOR (3+ CARACTERES)…",
};

const FILTROS: FilterDef[] = [
  { type: "select", key: "estado", label: "ESTADO", options: ESTADO_COMPRA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  proveedorFilter,
  { type: "date", key: "emision_desde", label: "EMISIÓN DESDE" },
  { type: "date", key: "emision_hasta", label: "EMISIÓN HASTA" },
];

/** Campos del filtro avanzado: claves = lista blanca del backend de compras. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "NÚM. DOCUMENTO", type: "text" },
  { key: "proveedor", label: "PROVEEDOR", type: "text" },
  { key: "identificacion", label: "IDENTIFICACIÓN", type: "text" },
  { key: "fecha_emision", label: "FECHA EMISIÓN", type: "date" },
  { key: "fecha_autorizacion", label: "FECHA AUTORIZA SRI", type: "date" },
  { key: "tipo_compra", label: "TIPO COMPRA", type: "text" },
  { key: "tipo_credito", label: "TIPO CRÉDITO", type: "text" },
  { key: "porcentaje", label: "%", type: "text" },
  { key: "subtotal", label: "SUBTOTAL", type: "number" },
  { key: "imponible", label: "IMPONIBLE", type: "number" },
  { key: "imponible_0", label: "IMPONIBLE 0%", type: "number" },
  { key: "iva", label: "I.V.A.", type: "number" },
  { key: "total", label: "TOTAL", type: "number" },
  { key: "pagado", label: "PAGADO", type: "number" },
  { key: "retencion", label: "RETENCIÓN", type: "number" },
  { key: "saldo", label: "SALDO", type: "number" },
  { key: "estado", label: "ESTADO", type: "enum", options: ESTADO_COMPRA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
];

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

function pieMonto(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearDinero(valor ?? 0)}</span>;
}

function celdaMonto(valor: number) {
  return <span className="block text-right tabular-nums whitespace-nowrap">{formatearDinero(valor)}</span>;
}

function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap uppercase">{textoOpcional(valor)}</span>;
}

function pieCuenta(clave: keyof TotalesCompras) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

interface ComprasTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVO BORRADOR). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: FilaCompra) => void;
  onEditar: (fila: FilaCompra) => void;
  onEliminar: (fila: FilaCompra) => void;
}

/** Columnas de COMPRAS en el orden de la spec. Las columnas de dinero tienen pie de totales. */
function columnasCompras(
  onAbrir: (fila: FilaCompra) => void,
  onEditar: (fila: FilaCompra) => void,
  onEliminar: (fila: FilaCompra) => void,
): DataTableColumn<FilaCompra>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numeroDocumento,
      header: "NÚM. DOCUMENTO",
      meta: { label: "NÚM. DOCUMENTO", exportKey: "numero_documento", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">TOTALES</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.numeroDocumento}</span>,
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
      id: "identificacion",
      accessorFn: (row) => row.proveedorIdentificacion,
      header: "IDENTIFICACIÓN",
      enableSorting: false,
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.proveedorIdentificacion),
    },
    {
      id: "fecha_emision",
      accessorFn: (row) => row.fechaEmision,
      header: "FECHA EMISIÓN",
      meta: { label: "FECHA EMISIÓN", exportKey: "fecha_emision" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaEmision) || TEXTO_VACIO}</span>,
    },
    {
      id: "fecha_autorizacion",
      accessorFn: (row) => row.fechaAutorizacionSri ?? "",
      header: "FECHA AUTORIZA SRI",
      enableSorting: false,
      meta: { label: "FECHA AUTORIZA SRI", exportKey: "fecha_autorizacion" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.fechaAutorizacionSri) || TEXTO_VACIO}</span>,
    },
    {
      id: "tipo_compra",
      accessorFn: (row) => row.tipoCompraCodigo ?? "",
      header: "TIPO COMPRA",
      enableSorting: false,
      meta: { label: "TIPO COMPRA", exportKey: "tipo_compra" },
      cell: ({ row }) => celdaTexto(row.original.tipoCompraDescripcion ? `${row.original.tipoCompraCodigo} · ${row.original.tipoCompraDescripcion}` : null),
    },
    {
      id: "tipo_credito",
      accessorFn: (row) => row.tipoCreditoNombre ?? "",
      header: "TIPO CRÉDITO",
      enableSorting: false,
      meta: { label: "TIPO CRÉDITO", exportKey: "tipo_credito" },
      cell: ({ row }) => celdaTexto(row.original.tipoCreditoNombre),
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
      id: "imponible",
      accessorFn: (row) => row.imponible,
      header: "IMPONIBLE",
      enableSorting: false,
      meta: { label: "IMPONIBLE", exportKey: "imponible", footer: pieCuenta("imponible") },
      cell: ({ row }) => celdaMonto(row.original.imponible),
    },
    {
      id: "imponible_0",
      accessorFn: (row) => row.imponible0,
      header: "IMPONIBLE 0%",
      enableSorting: false,
      meta: { label: "IMPONIBLE 0%", exportKey: "imponible_0", footer: pieCuenta("imponible0") },
      cell: ({ row }) => celdaMonto(row.original.imponible0),
    },
    {
      id: "porcentaje",
      accessorFn: (row) => row.porcentaje,
      header: "%",
      enableSorting: false,
      meta: { label: "%", exportKey: "porcentaje" },
      cell: ({ row }) => <span className="block text-right tabular-nums">{formatearNumero(row.original.porcentaje)}</span>,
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
      id: "pagado",
      accessorFn: (row) => row.pagado,
      header: "PAGADO",
      enableSorting: false,
      meta: { label: "PAGADO", exportKey: "pagado", footer: pieCuenta("pagado") },
      cell: ({ row }) => celdaMonto(row.original.pagado),
    },
    {
      id: "retencion",
      accessorFn: (row) => row.retencion,
      header: "RETENCIÓN",
      enableSorting: false,
      meta: { label: "RETENCIÓN", exportKey: "retencion", footer: pieCuenta("retencion") },
      cell: ({ row }) => celdaMonto(row.original.retencion),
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
        const info = estadoCompraInfo(row.original.estado);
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

/** Pestaña LISTADO de compras: filtros, filtro avanzado, orden, columnas, export y pie de totales. */
export function ComprasTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<ComprasTableSectionProps>) {
  const columnas = columnasCompras(onAbrir, onEditar, onEliminar);

  const obtenerCompras = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaCompra>> => {
      const listado = await comprasApi.listarCompras(aConsulta(params));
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
    <DataTable<FilaCompra>
      tableId="compras-listado"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[COMPRAS_KEY, "listado"]}
      fetcher={obtenerCompras}
      exportConfig={{ endpoint: COMPRAS_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="BUSCAR POR NÚMERO, PROVEEDOR O IDENTIFICACIÓN"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="SIN COMPRAS"
      emptyDescription="NO HAY COMPRAS QUE COINCIDAN CON LA BÚSQUEDA O LOS FILTROS."
    />
  );
}
