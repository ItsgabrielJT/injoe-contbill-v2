"use client";

import { EyeIcon, PencilIcon, Trash2Icon } from "lucide-react";
import { useCallback, useMemo, type ReactNode } from "react";
import {
  DataTable,
  RowActions,
  type DataTableColumn,
  type DataTableQueryParams,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { formatearFecha } from "@/shared/lib/formato";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { ETIQUETA_TIPO_CLIENTE, type Cliente } from "@/modules/clientes/domain/entities";
import { CLIENTES_KEY } from "@/modules/clientes/domain/query-keys";
import { CLIENTES_EXPORTAR_ENDPOINT, listarClientes } from "@/modules/clientes/infrastructure/clientes-api";

const TEXTO_VACIO = "—";

/** Campos del filtro avanzado: claves = lista blanca del backend de clientes. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "identificacion", label: "Cédula / RUC", type: "text" },
  { key: "nombres", label: "Nombres", type: "text" },
  { key: "razon_social", label: "Razón social", type: "text" },
  {
    key: "tipo_cliente",
    label: "Tipo de cliente",
    type: "enum",
    options: [
      { value: "PERSONA_NATURAL", label: "Persona natural" },
      { value: "PERSONA_JURIDICA", label: "Persona jurídica" },
    ],
  },
  { key: "provincia", label: "Provincia", type: "text" },
  { key: "canton", label: "Cantón", type: "text" },
  { key: "parroquia", label: "Parroquia", type: "text" },
  { key: "correos", label: "Correos", type: "text" },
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

function celdaTexto(valor: string | null | undefined, mayusculas = true) {
  return <span className={mayusculas ? "whitespace-nowrap uppercase" : "whitespace-nowrap"}>{valor ? valor : TEXTO_VACIO}</span>;
}

interface ClientesTableSectionProps {
  /** Botones extra de la barra (p. ej. Nuevo cliente). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: Cliente) => void;
  onEditar: (fila: Cliente) => void;
  onEliminar: (fila: Cliente) => void;
}

/** Columnas de clientes. Los ids de orden son las claves de la lista blanca del backend; exportKey, las del export. */
function columnasClientes(
  onAbrir: (fila: Cliente) => void,
  onEditar: (fila: Cliente) => void,
  onEliminar: (fila: Cliente) => void,
): DataTableColumn<Cliente>[] {
  return [
    {
      id: "identificacion",
      accessorFn: (row) => row.identificacion,
      header: "Cédula / RUC",
      meta: { label: "CÉDULA / RUC", exportKey: "identificacion", hideable: false },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.identificacion}</span>,
    },
    {
      id: "nombres",
      accessorFn: (row) => row.nombres,
      header: "Nombres",
      meta: { label: "NOMBRES", exportKey: "nombres" },
      cell: ({ row }) => celdaTexto(row.original.nombres),
    },
    {
      id: "correos",
      accessorFn: (row) => row.correoPrincipal ?? "",
      header: "Correo",
      meta: { label: "CORREO", exportKey: "correo", normalCase: true },
      cell: ({ row }) => celdaTexto(row.original.correoPrincipal, false),
    },
    {
      id: "telefono",
      accessorFn: (row) => row.telefonos[0] ?? "",
      header: "Teléfono",
      enableSorting: false,
      meta: { label: "TELÉFONO", exportKey: "telefono" },
      cell: ({ row }) => celdaTexto(row.original.telefonos[0]),
    },
    {
      id: "tipo_cliente",
      accessorFn: (row) => row.tipoCliente,
      header: "Tipo",
      meta: { label: "TIPO", exportKey: "tipo_cliente", normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{ETIQUETA_TIPO_CLIENTE[row.original.tipoCliente]}</span>,
    },
    {
      id: "razon_social",
      accessorFn: (row) => row.razonSocial ?? "",
      header: "Razón social",
      enableSorting: false,
      meta: { label: "RAZÓN SOCIAL", exportKey: "razon_social", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.razonSocial),
    },
    {
      id: "direccion",
      accessorFn: (row) => row.direcciones[0] ?? "",
      header: "Dirección",
      enableSorting: false,
      meta: { label: "DIRECCIÓN", exportKey: "direccion", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.direcciones[0]),
    },
    {
      id: "provincia",
      accessorFn: (row) => row.provincia ?? "",
      header: "Provincia",
      enableSorting: false,
      meta: { label: "PROVINCIA", exportKey: "provincia", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.provincia),
    },
    {
      id: "canton",
      accessorFn: (row) => row.canton ?? "",
      header: "Cantón",
      enableSorting: false,
      meta: { label: "CANTÓN", exportKey: "canton", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.canton),
    },
    {
      id: "parroquia",
      accessorFn: (row) => row.parroquia ?? "",
      header: "Parroquia",
      enableSorting: false,
      meta: { label: "PARROQUIA", exportKey: "parroquia", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.parroquia),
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

/** Listado de clientes: búsqueda, filtro avanzado, orden, columnas, export y paginación en servidor. */
export function ClientesTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<ClientesTableSectionProps>) {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const columnas = useMemo(() => columnasClientes(onAbrir, onEditar, onEliminar), [onAbrir, onEditar, onEliminar]);

  const obtenerClientes = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Cliente>> => {
      const respuesta = await listarClientes(token, {
        page: params.page,
        size: params.size,
        search: params.search,
        sort: params.sort,
        filters: params.filters,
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
    <DataTable<Cliente>
      tableId="clientes-listado"
      columns={columnas}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[CLIENTES_KEY, "listado", puntoActivo?.id ?? null]}
      fetcher={obtenerClientes}
      exportConfig={{ endpoint: CLIENTES_EXPORTAR_ENDPOINT }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por cédula, nombres o correo"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin clientes"
      emptyDescription="No hay clientes que coincidan con la búsqueda o los filtros."
    />
  );
}
