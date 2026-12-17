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
import type { Bodega } from "@/modules/inventario/domain/entities";
import { INVENTARIO_KEY } from "@/modules/inventario/domain/query-keys";
import { listarBodegas } from "@/modules/inventario/infrastructure/inventario-api";

const TEXTO_VACIO = "—";

/** Columnas de BODEGAS con acciones de fila (editar y eliminar). */
function columnasBodegas(
  onEditar: (bodega: Bodega) => void,
  onEliminar: (bodega: Bodega) => void,
): DataTableColumn<Bodega>[] {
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
      id: "ubicacion",
      accessorFn: (row) => row.ubicacion ?? "",
      header: "Ubicación",
      enableSorting: false,
      meta: { label: "UBICACIÓN" },
      cell: ({ row }) => <span>{row.original.ubicacion || TEXTO_VACIO}</span>,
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

interface BodegasTableSectionProps {
  toolbarActions?: ReactNode;
  onEditar: (bodega: Bodega) => void;
  onEliminar: (bodega: Bodega) => void;
}

/** Pestaña BODEGAS: listado paginado en servidor con búsqueda y acciones de fila. */
export function BodegasTableSection({ toolbarActions, onEditar, onEliminar }: Readonly<BodegasTableSectionProps>) {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";

  const obtenerBodegas = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Bodega>> => {
      const respuesta = await listarBodegas(token, { page: params.page, size: params.size, search: params.search });
      return { items: respuesta.data, total: respuesta.total, page: respuesta.page, size: respuesta.size };
    },
    [token],
  );

  return (
    <DataTable<Bodega>
      tableId="inventario-bodegas"
      columns={columnasBodegas(onEditar, onEliminar)}
      queryKey={[INVENTARIO_KEY, "bodegas", puntoActivo?.id ?? null]}
      fetcher={obtenerBodegas}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar bodega"
      toolbarActions={toolbarActions}
      emptyTitle="Sin bodegas"
      emptyDescription="Crea una bodega antes de registrar movimientos de inventario."
    />
  );
}
