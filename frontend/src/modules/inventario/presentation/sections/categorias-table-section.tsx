"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import { useCallback, type ReactNode } from "react";
import {
  DataTable,
  RowActions,
  type DataTableColumn,
  type DataTableQueryParams,
  type PageResult,
} from "@/shared/components/data-table";
import { StatusBadge } from "@/shared/components/status-badge";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { CategoriaProducto } from "@/modules/inventario/domain/entities";
import { INVENTARIO_KEY } from "@/modules/inventario/domain/query-keys";
import { listarCategorias } from "@/modules/inventario/infrastructure/inventario-api";

const TEXTO_VACIO = "—";

/** Columnas de CATEGORÍAS con acciones de fila (editar y eliminar). */
function columnasCategorias(
  onEditar: (categoria: CategoriaProducto) => void,
  onEliminar: (categoria: CategoriaProducto) => void,
): DataTableColumn<CategoriaProducto>[] {
  return [
    {
      id: "nombre",
      accessorFn: (row) => row.nombre,
      header: "Nombre",
      enableSorting: false,
      meta: { label: "NOMBRE", hideable: false },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.nombre}</span>,
    },
    {
      id: "descripcion",
      accessorFn: (row) => row.descripcion ?? "",
      header: "Descripción",
      enableSorting: false,
      meta: { label: "DESCRIPCIÓN" },
      cell: ({ row }) => <span>{row.original.descripcion || TEXTO_VACIO}</span>,
    },
    {
      id: "activo",
      accessorFn: (row) => row.activo,
      header: "Estado",
      enableSorting: false,
      meta: { label: "ESTADO" },
      cell: ({ row }) => <StatusBadge active={row.original.activo} activeLabel="Activa" inactiveLabel="Inactiva" />,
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
              { label: "Editar", icon: PencilIcon, onClick: () => onEditar(row.original) },
              { label: "Eliminar", icon: Trash2Icon, tone: "danger" as const, onClick: () => onEliminar(row.original) },
            ]}
          />
        </div>
      ),
    },
  ];
}

interface CategoriasTableSectionProps {
  toolbarActions?: ReactNode;
  onEditar: (categoria: CategoriaProducto) => void;
  onEliminar: (categoria: CategoriaProducto) => void;
}

/** Pestaña CATEGORÍAS: listado paginado en servidor con búsqueda y acciones de fila. */
export function CategoriasTableSection({ toolbarActions, onEditar, onEliminar }: Readonly<CategoriasTableSectionProps>) {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";

  const obtenerCategorias = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<CategoriaProducto>> => {
      const respuesta = await listarCategorias(token, { page: params.page, size: params.size, search: params.search });
      return { items: respuesta.data, total: respuesta.total, page: respuesta.page, size: respuesta.size };
    },
    [token],
  );

  return (
    <DataTable<CategoriaProducto>
      tableId="inventario-categorias"
      columns={columnasCategorias(onEditar, onEliminar)}
      queryKey={[INVENTARIO_KEY, "categorias", puntoActivo?.id ?? null]}
      fetcher={obtenerCategorias}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar categoría"
      toolbarActions={toolbarActions}
      emptyTitle="Sin categorías"
      emptyDescription="Crea una categoría antes de registrar productos."
    />
  );
}
