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
import {
  serializeConditions,
  type AdvancedFilterCondition,
} from "@/shared/components/data-table/advanced-filter";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { StatusBadge } from "@/shared/components/status-badge";
import { formatearFecha } from "@/shared/lib/formato";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { gruposProveedorApi, useListaCatalogo } from "@/modules/catalogos";
import type { Proveedor } from "../../domain/entities";
import { PROVEEDORES_KEY } from "../../domain/query-keys";
import { PROVEEDORES_EXPORTAR_ENDPOINT, listarProveedores } from "../../infrastructure/proveedores-api";

const TEXTO_VACIO = "—";

/** Estado activo/inactivo del selector: viaja como "true"/"false" (también al export). */
function parseActivo(valor: string | number | undefined): boolean | undefined {
  if (valor === "true") return true;
  if (valor === "false") return false;
  return undefined;
}

/**
 * El selector de grupo del filtro avanzado manda texto; el backend espera el id numérico.
 * Las condiciones ya vienen validadas por la tabla, así que el JSON es seguro de leer.
 */
function filtrosConGrupoNumerico(raw: string | undefined): string | undefined {
  if (raw === undefined) return undefined;
  const condiciones = JSON.parse(raw) as AdvancedFilterCondition[];
  return serializeConditions(
    condiciones.map((cond) => {
      if (cond.field !== "grupo_proveedor_id" || cond.value === undefined) return cond;
      const value = Array.isArray(cond.value) ? cond.value.map(Number) : Number(cond.value);
      return { ...cond, value };
    }),
  );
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
];

/** Campos del filtro avanzado: claves = lista blanca del backend de proveedores. */
function camposAvanzados(opcionesGrupos: { value: string; label: string }[]): AdvancedFilterField[] {
  return [
    { key: "identificacion", label: "RUC / Cédula", type: "text" },
    { key: "nombres", label: "Nombre", type: "text" },
    { key: "razon_social", label: "Razón social", type: "text" },
    {
      key: "tipo_persona",
      label: "Tipo de persona",
      type: "enum",
      options: [
        { value: "PERSONA_NATURAL", label: "Persona natural" },
        { value: "PERSONA_JURIDICA", label: "Persona jurídica" },
      ],
    },
    { key: "direccion", label: "Dirección", type: "text" },
    { key: "telefono", label: "Teléfono", type: "text" },
    { key: "correo", label: "Correo", type: "text" },
    {
      key: "activo",
      label: "Estado",
      type: "enum",
      options: [
        { value: "SI", label: "Sí", tone: "success" },
        { value: "NO", label: "No", tone: "neutral" },
      ],
    },
    {
      key: "grupo_proveedor_id",
      label: "Grupo de proveedor",
      type: "enum",
      options: opcionesGrupos.map((grupo) => ({ value: grupo.value, label: grupo.label })),
    },
    { key: "creado_en", label: "Creado en", type: "date" },
    { key: "actualizado_en", label: "Actualizado en", type: "date" },
  ];
}

/** Texto de datos del usuario: se muestra en mayúsculas. */
function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap uppercase">{valor ? valor : TEXTO_VACIO}</span>;
}

function etiquetaTipoPersona(tipo: Proveedor["tipoPersona"]): string {
  return tipo === "PERSONA_JURIDICA" ? "Persona jurídica" : "Persona natural";
}

/** Columnas de proveedores. Las ocultas por defecto siguen disponibles para el export. */
function columnasProveedores(
  onAbrir: (fila: Proveedor) => void,
  onEditar: (fila: Proveedor) => void,
  onEliminar: (fila: Proveedor) => void,
): DataTableColumn<Proveedor>[] {
  return [
    {
      id: "identificacion",
      accessorFn: (row) => row.identificacion,
      header: "RUC / Cédula",
      meta: { label: "RUC / CÉDULA", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.identificacion),
    },
    {
      id: "nombres",
      accessorFn: (row) => row.nombres,
      header: "Nombre",
      meta: { label: "NOMBRE", exportKey: "nombres" },
      cell: ({ row }) => celdaTexto(row.original.nombres),
    },
    {
      id: "grupo",
      accessorFn: (row) => row.grupoProveedorNombre ?? "",
      header: "Grupo de proveedor",
      enableSorting: false,
      meta: { label: "GRUPO DE PROVEEDOR", exportKey: "grupo" },
      cell: ({ row }) => celdaTexto(row.original.grupoProveedorNombre),
    },
    {
      id: "telefono",
      accessorFn: (row) => row.telefono ?? "",
      header: "Teléfono",
      meta: { label: "TELÉFONO", exportKey: "telefono" },
      cell: ({ row }) => celdaTexto(row.original.telefono),
    },
    {
      id: "correo",
      accessorFn: (row) => row.correo ?? "",
      header: "Correo",
      meta: { label: "CORREO", exportKey: "correo", normalCase: true },
      cell: ({ row }) => celdaTexto(row.original.correo),
    },
    {
      id: "activo",
      accessorFn: (row) => row.activo,
      header: "Estado",
      meta: { label: "ESTADO", exportKey: "activo" },
      cell: ({ row }) => <StatusBadge active={row.original.activo} />,
    },
    {
      id: "tipo_persona",
      accessorFn: (row) => row.tipoPersona,
      header: "Tipo de persona",
      enableSorting: false,
      meta: { label: "TIPO DE PERSONA", exportKey: "tipo_persona", defaultHidden: true, normalCase: true },
      cell: ({ row }) => celdaTexto(etiquetaTipoPersona(row.original.tipoPersona)),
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
      accessorFn: (row) => row.direccion ?? "",
      header: "Dirección",
      enableSorting: false,
      meta: { label: "DIRECCIÓN", exportKey: "direccion", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.direccion),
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
              { label: "Eliminar", icon: Trash2Icon, tone: "danger", onClick: () => onEliminar(row.original) },
            ]}
          />
        </div>
      ),
    },
  ];
}

interface ProveedoresTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVO PROVEEDOR). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: Proveedor) => void;
  onEditar: (fila: Proveedor) => void;
  onEliminar: (fila: Proveedor) => void;
}

/** Pestaña de proveedores: búsqueda, estado, filtro avanzado, orden, columnas, paginación servidor y export. */
export function ProveedoresTableSection({ toolbarActions, onAbrir, onEditar, onEliminar }: Readonly<ProveedoresTableSectionProps>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const grupos = useListaCatalogo(gruposProveedorApi, true);
  const opcionesGrupos = useMemo(
    () => (grupos.data ?? []).map((grupo) => ({ value: String(grupo.id), label: grupo.nombre })),
    [grupos.data],
  );
  const campos = useMemo(() => camposAvanzados(opcionesGrupos), [opcionesGrupos]);

  const obtenerProveedores = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Proveedor>> => {
      const respuesta = await listarProveedores(token, {
        page: params.page,
        size: params.size,
        search: params.search,
        activo: parseActivo(params.activo),
        filters: filtrosConGrupoNumerico(params.filters),
        sort: params.sort,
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
    <DataTable<Proveedor>
      tableId="proveedores-listado"
      columns={columnasProveedores(onAbrir, onEditar, onEliminar)}
      filters={FILTROS}
      advancedFilter={{ fields: campos }}
      queryKey={[PROVEEDORES_KEY, "listado"]}
      fetcher={obtenerProveedores}
      exportConfig={{ endpoint: PROVEEDORES_EXPORTAR_ENDPOINT, formatParam: "format" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por RUC, nombre o correo"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin proveedores"
      emptyDescription="No hay proveedores que coincidan con la búsqueda o los filtros."
    />
  );
}
