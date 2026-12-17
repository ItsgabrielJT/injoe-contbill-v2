"use client";

import { useCallback, type ReactNode } from "react";
import {
  DataTable,
  type DataTableColumn,
  type DataTableQueryParams,
  type FilterDef,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { StatusBadge } from "@/shared/components/status-badge";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { formatearNumero } from "@/shared/lib/formato";
import {
  etiquetaImpuesto,
  formatoCantidad,
  formatoPrecio,
  TIPOS_IMPUESTO,
  type Producto,
} from "@/modules/inventario/domain/entities";
import { INVENTARIO_KEY } from "@/modules/inventario/domain/query-keys";
import { PRODUCTOS_EXPORTAR_ENDPOINT, listarProductos } from "@/modules/inventario/infrastructure/inventario-api";

const TEXTO_VACIO = "—";

/** Convierte el valor de un filtro booleano (texto "true" / "false") en booleano o undefined. */
function parseBooleano(valor: string | number | undefined): boolean | undefined {
  if (valor === "true") return true;
  if (valor === "false") return false;
  return undefined;
}

const FILTROS: FilterDef[] = [
  {
    type: "select",
    key: "activo",
    label: "Estado",
    options: [
      { value: "true", label: "Activo" },
      { value: "false", label: "Inactivo" },
    ],
  },
  {
    type: "select",
    key: "aplica_inventario",
    label: "Inventario",
    options: [
      { value: "true", label: "Aplica stock" },
      { value: "false", label: "No aplica stock" },
    ],
  },
];

const OPCIONES_SI_NO = [
  { value: "SI", label: "Sí", tone: "success" as const },
  { value: "NO", label: "No", tone: "neutral" as const },
];

/** Campos del filtro avanzado: claves = lista blanca del backend de productos. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "codigo", label: "Código", type: "text" },
  { key: "codigo_barras", label: "Código de barras", type: "text" },
  { key: "nombre", label: "Nombre", type: "text" },
  { key: "descripcion", label: "Descripción", type: "text" },
  { key: "categoria", label: "Categoría", type: "text" },
  { key: "precio_venta", label: "Precio", type: "number" },
  { key: "stock_total", label: "Stock", type: "number" },
  { key: "stock_minimo", label: "Stock mínimo", type: "number" },
  { key: "unidad_medida", label: "Unidad de medida", type: "text" },
  { key: "peso", label: "Peso", type: "number" },
  {
    key: "tipo_impuesto",
    label: "Impuesto",
    type: "enum",
    options: TIPOS_IMPUESTO.map((item) => ({ value: item.value, label: item.label })),
  },
  { key: "aplica_iva", label: "Aplica IVA", type: "enum", options: OPCIONES_SI_NO },
  { key: "aplica_inventario", label: "Aplica inventario", type: "enum", options: OPCIONES_SI_NO },
  { key: "activo", label: "Activo", type: "enum", options: OPCIONES_SI_NO },
  { key: "creado_en", label: "Creado en", type: "date" },
  { key: "actualizado_en", label: "Actualizado en", type: "date" },
];

function textoSiNo(valor: boolean): string {
  return valor ? "Sí" : "No";
}

function pieStock(summary: Record<string, number> | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearNumero(summary?.stock_total ?? 0)}</span>;
}

/** Columnas de PRODUCTOS. Las de orden usan la clave de orden del backend como id. */
function columnasProductos(): DataTableColumn<Producto>[] {
  return [
    {
      id: "codigo",
      accessorFn: (row) => row.codigo,
      header: "Código",
      meta: {
        label: "Código",
        exportKey: "codigo",
        hideable: false,
        footer: () => <span className="font-semibold whitespace-nowrap">Totales</span>,
      },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.codigo}</span>,
    },
    {
      id: "nombre",
      accessorFn: (row) => row.nombre,
      header: "Nombre",
      meta: { label: "NOMBRE", exportKey: "nombre", hideable: false },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.nombre}</span>,
    },
    {
      id: "categoria",
      accessorFn: (row) => row.categoriaNombre ?? "",
      header: "Categoría",
      meta: { label: "CATEGORÍA", exportKey: "categoria" },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.categoriaNombre || TEXTO_VACIO}</span>,
    },
    {
      id: "precio_venta",
      accessorFn: (row) => row.precioVenta,
      header: "Precio",
      meta: { label: "PRECIO", exportKey: "precio_venta" },
      cell: ({ row }) => <span className="block text-right tabular-nums whitespace-nowrap">{formatoPrecio(row.original.precioVenta)}</span>,
    },
    {
      id: "stock_total",
      accessorFn: (row) => row.stockTotal,
      header: "Stock",
      meta: { label: "STOCK", exportKey: "stock_total", footer: pieStock },
      cell: ({ row }) => (
        <span className="block text-right tabular-nums whitespace-nowrap">
          {row.original.aplicaInventario ? formatoCantidad(row.original.stockTotal) : "No aplica"}
        </span>
      ),
    },
    {
      id: "tipo_impuesto",
      accessorFn: (row) => row.tipoImpuesto,
      header: "Impuesto",
      meta: { label: "IMPUESTO", exportKey: "tipo_impuesto", normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{etiquetaImpuesto(row.original.tipoImpuesto)}</span>,
    },
    {
      id: "activo",
      accessorFn: (row) => row.activo,
      header: "Estado",
      meta: { label: "ESTADO", exportKey: "activo" },
      cell: ({ row }) => <StatusBadge active={row.original.activo} />,
    },
    {
      id: "codigo_barras",
      accessorFn: (row) => row.codigoBarras ?? "",
      header: "Código de barras",
      enableSorting: false,
      meta: { label: "CÓDIGO DE BARRAS", exportKey: "codigo_barras", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.codigoBarras || TEXTO_VACIO}</span>,
    },
    {
      id: "descripcion",
      accessorFn: (row) => row.descripcion ?? "",
      header: "Descripción",
      enableSorting: false,
      meta: { label: "DESCRIPCIÓN", exportKey: "descripcion", defaultHidden: true },
      cell: ({ row }) => <span>{row.original.descripcion || TEXTO_VACIO}</span>,
    },
    {
      id: "aplica_iva",
      accessorFn: (row) => textoSiNo(row.aplicaIva),
      header: "Aplica IVA",
      enableSorting: false,
      meta: { label: "APLICA IVA", exportKey: "aplica_iva", defaultHidden: true, normalCase: true },
      cell: ({ row }) => <span>{textoSiNo(row.original.aplicaIva)}</span>,
    },
    {
      id: "aplica_inventario",
      accessorFn: (row) => textoSiNo(row.aplicaInventario),
      header: "Aplica inventario",
      enableSorting: false,
      meta: { label: "APLICA INVENTARIO", exportKey: "aplica_inventario", defaultHidden: true, normalCase: true },
      cell: ({ row }) => <span>{textoSiNo(row.original.aplicaInventario)}</span>,
    },
    {
      id: "stock_minimo",
      accessorFn: (row) => row.stockMinimo,
      header: "Stock mínimo",
      enableSorting: false,
      meta: { label: "STOCK MÍNIMO", exportKey: "stock_minimo", defaultHidden: true },
      cell: ({ row }) => <span className="block text-right tabular-nums">{formatoCantidad(row.original.stockMinimo)}</span>,
    },
    {
      id: "unidad_medida",
      accessorFn: (row) => row.unidadMedida,
      header: "Unidad de medida",
      enableSorting: false,
      meta: { label: "UNIDAD DE MEDIDA", exportKey: "unidad_medida", defaultHidden: true },
      cell: ({ row }) => <span>{row.original.unidadMedida}</span>,
    },
    {
      id: "peso",
      accessorFn: (row) => row.peso ?? 0,
      header: "Peso",
      enableSorting: false,
      meta: { label: "PESO", exportKey: "peso", defaultHidden: true },
      cell: ({ row }) => (
        <span className="block text-right tabular-nums">{row.original.peso == null ? TEXTO_VACIO : formatearNumero(row.original.peso)}</span>
      ),
    },
  ];
}

interface ProductosTableSectionProps {
  /** Botones extra de la barra (p. ej. REPORTE y NUEVO PRODUCTO). */
  toolbarActions?: ReactNode;
  onAbrir: (producto: Producto) => void;
}

/** Pestaña PRODUCTOS: filtros, filtro avanzado, orden, columnas, export a Excel / PDF y pie de totales. */
export function ProductosTableSection({ toolbarActions, onAbrir }: Readonly<ProductosTableSectionProps>) {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const columnas = columnasProductos();

  const obtenerProductos = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Producto>> => {
      const respuesta = await listarProductos(token, {
        page: params.page,
        size: params.size,
        search: params.search,
        sort: params.sort,
        filters: params.filters,
        activo: parseBooleano(params.activo),
        aplica_inventario: parseBooleano(params.aplica_inventario),
      });
      return {
        items: respuesta.data,
        total: respuesta.total,
        page: respuesta.page,
        size: respuesta.size,
        summary: { stock_total: Number(respuesta.totales?.stock_total ?? 0) },
      };
    },
    [token],
  );

  return (
    <DataTable<Producto>
      tableId="inventario-productos"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[INVENTARIO_KEY, "productos", puntoActivo?.id ?? null]}
      fetcher={obtenerProductos}
      exportConfig={{ endpoint: PRODUCTOS_EXPORTAR_ENDPOINT, formatParam: "format" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por código, código de barras o nombre"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin productos"
      emptyDescription="No hay productos que coincidan con la búsqueda o los filtros."
    />
  );
}
