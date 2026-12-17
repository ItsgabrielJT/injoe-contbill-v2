"use client";

import { EyeIcon, PencilIcon, Trash2Icon } from "lucide-react";
import { useCallback, useMemo, type ReactNode } from "react";
import {
  DataTable,
  RowActions,
  type DataTableColumn,
  type DataTableQueryParams,
  type FilterDef,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { formatearFecha } from "@/shared/lib/formato";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import {
  CATEGORIAS_SERVICIO,
  TIPOS_IMPUESTO,
  etiquetaCategoria,
  etiquetaImpuesto,
  type CategoriaServicio,
  type Servicio,
} from "@/modules/servicios/domain/entities";
import { SERVICIOS_KEY } from "@/modules/servicios/domain/query-keys";
import { SERVICIOS_EXPORTAR_ENDPOINT, listarServicios } from "@/modules/servicios/infrastructure/servicios-api";

const TEXTO_VACIO = "—";

/** Campos del filtro avanzado: claves = lista blanca del backend de servicios. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "codigo", label: "Código", type: "text" },
  { key: "nombre", label: "Nombre", type: "text" },
  { key: "descripcion", label: "Descripción", type: "text" },
  {
    key: "categoria",
    label: "Categoría",
    type: "enum",
    options: CATEGORIAS_SERVICIO.map((item) => ({ value: item.value, label: item.label })),
  },
  {
    key: "tipo_impuesto",
    label: "Impuesto",
    type: "enum",
    options: TIPOS_IMPUESTO.map((item) => ({ value: item.value, label: item.label })),
  },
  { key: "precio_venta", label: "Precio", type: "number" },
  { key: "peso", label: "Peso", type: "number" },
  {
    key: "aplica_iva",
    label: "Aplica IVA",
    type: "enum",
    options: [
      { value: "SI", label: "Sí", tone: "success" },
      { value: "NO", label: "No", tone: "neutral" },
    ],
  },
  {
    key: "activo",
    label: "Activo",
    type: "enum",
    options: [
      { value: "SI", label: "Sí", tone: "success" },
      { value: "NO", label: "No", tone: "neutral" },
    ],
  },
  { key: "creado_en", label: "Creado en", type: "date" },
  { key: "actualizado_en", label: "Actualizado en", type: "date" },
];

/** Filtros rápidos: `activo` y `categoria` son las mismas claves que recibe el export. */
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
    key: "categoria",
    label: "Categoría",
    options: CATEGORIAS_SERVICIO.map((item) => ({ value: item.value, label: item.label })),
  },
];

function formatoPrecio(valor: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(valor);
}

function parseCategoria(valor: string | number | undefined): CategoriaServicio | undefined {
  return CATEGORIAS_SERVICIO.find((item) => item.value === valor)?.value;
}

function parseActivo(valor: string | number | undefined): boolean | undefined {
  if (valor === "true") return true;
  if (valor === "false") return false;
  return undefined;
}

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap uppercase">{valor ? valor : TEXTO_VACIO}</span>;
}

interface ServiciosTableSectionProps {
  /** Botones extra de la barra (p. ej. Nuevo servicio). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: Servicio) => void;
  onEditar: (fila: Servicio) => void;
  onEliminar: (fila: Servicio) => void;
}

/** Columnas de servicios. Los ids de orden son las claves de la lista blanca del backend; exportKey, las del export. */
function columnasServicios(
  onAbrir: (fila: Servicio) => void,
  onEditar: (fila: Servicio) => void,
  onEliminar: (fila: Servicio) => void,
): DataTableColumn<Servicio>[] {
  return [
    {
      id: "codigo",
      accessorFn: (row) => row.codigo,
      header: "Código",
      meta: { label: "CÓDIGO", exportKey: "codigo" },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium uppercase">{row.original.codigo}</span>,
    },
    {
      id: "nombre",
      accessorFn: (row) => row.nombre,
      header: "Nombre",
      meta: { label: "NOMBRE", exportKey: "nombre" },
      cell: ({ row }) => celdaTexto(row.original.nombre),
    },
    {
      id: "descripcion",
      accessorFn: (row) => row.descripcion ?? "",
      header: "Descripción",
      meta: { label: "DESCRIPCIÓN", exportKey: "descripcion" },
      cell: ({ row }) => celdaTexto(row.original.descripcion),
    },
    {
      id: "categoria",
      accessorFn: (row) => row.categoria ?? "",
      header: "Categoría",
      meta: { label: "CATEGORÍA", exportKey: "categoria", normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{etiquetaCategoria(row.original.categoria)}</span>,
    },
    {
      id: "precio_venta",
      accessorFn: (row) => row.precioVenta,
      header: "Precio",
      meta: { label: "PRECIO", exportKey: "precio_venta" },
      cell: ({ row }) => <span className="block text-right tabular-nums whitespace-nowrap">{formatoPrecio(row.original.precioVenta)}</span>,
    },
    {
      id: "tipo_impuesto",
      accessorFn: (row) => row.tipoImpuesto,
      header: "Impuesto",
      meta: { label: "IMPUESTO", exportKey: "tipo_impuesto", normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{etiquetaImpuesto(row.original.tipoImpuesto)}</span>,
    },
    {
      id: "aplica_iva",
      accessorFn: (row) => row.aplicaIva,
      header: "Aplica IVA",
      enableSorting: false,
      meta: { label: "APLICA IVA", exportKey: "aplica_iva", defaultHidden: true, normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.aplicaIva ? "Sí" : "No"}</span>,
    },
    {
      id: "peso",
      accessorFn: (row) => row.peso ?? "",
      header: "Peso",
      enableSorting: false,
      meta: { label: "PESO", exportKey: "peso", defaultHidden: true },
      cell: ({ row }) => <span className="block text-right tabular-nums">{row.original.peso ?? TEXTO_VACIO}</span>,
    },
    {
      id: "activo",
      accessorFn: (row) => row.activo,
      header: "Estado",
      meta: { label: "ESTADO", exportKey: "activo" },
      cell: ({ row }) => (
        <span className={row.original.activo ? "chip chip--success" : "chip chip--neutral"}>
          {row.original.activo ? "Activo" : "Inactivo"}
        </span>
      ),
    },
    {
      id: "creado_en",
      accessorFn: (row) => row.creadoEn ?? "",
      header: "Creado en",
      enableSorting: false,
      meta: { label: "CREADO EN", exportKey: "creado_en", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.creadoEn) || TEXTO_VACIO}</span>,
    },
    {
      id: "acciones",
      header: "Acciones",
      enableSorting: false,
      meta: { label: "ACCIONES", hideable: false, exportable: false },
      cell: ({ row }) => (
        <div onClick={(event) => event.stopPropagation()}>
          <RowActions
            actions={[
              { label: "Ver", icon: EyeIcon, onClick: () => onAbrir(row.original) },
              { label: "Editar", icon: PencilIcon, onClick: () => onEditar(row.original) },
              { label: "Eliminar", icon: Trash2Icon, tone: "danger" as const, onClick: () => onEliminar(row.original) },
            ]}
          />
        </div>
      ),
    },
  ];
}

/** Listado de servicios: búsqueda, filtros rápidos, filtro avanzado, orden, columnas, export y paginación en servidor. */
export function ServiciosTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<ServiciosTableSectionProps>) {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const columnas = useMemo(() => columnasServicios(onAbrir, onEditar, onEliminar), [onAbrir, onEditar, onEliminar]);

  const obtenerServicios = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Servicio>> => {
      const respuesta = await listarServicios(token, {
        page: params.page,
        size: params.size,
        search: params.search,
        sort: params.sort,
        categoria: parseCategoria(params.categoria),
        activo: parseActivo(params.activo),
        filters: parseTexto(params.filters),
      });
      return {
        items: respuesta.data,
        total: respuesta.total,
        page: respuesta.page,
        size: respuesta.size,
      };
    },
    [token],
  );

  return (
    <DataTable<Servicio>
      tableId="servicios-listado"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[SERVICIOS_KEY, "listado", puntoActivo?.id ?? null]}
      fetcher={obtenerServicios}
      exportConfig={{ endpoint: SERVICIOS_EXPORTAR_ENDPOINT }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por código, nombre o descripción"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin servicios"
      emptyDescription="No hay servicios que coincidan con la búsqueda o los filtros."
    />
  );
}
