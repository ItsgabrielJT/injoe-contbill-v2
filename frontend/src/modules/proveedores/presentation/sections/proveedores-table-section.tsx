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
import { WhatsappLink } from "@/shared/components/whatsapp-link";
import { Badge } from "@/shared/components/ui/badge";
import { formatearFecha } from "@/shared/lib/formato";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { gruposProveedorApi, useListaCatalogo } from "@/modules/catalogos";
import type { Proveedor } from "../../domain/entities";
import { PROVEEDORES_KEY } from "../../domain/query-keys";
import { etiquetaTipoPersona, formatRetentionsSummary } from "../../domain/labels";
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

/** Columnas de proveedores, alineadas a disar (sin campos fiscales). Las ocultas por defecto siguen disponibles para el export. */
function columnasProveedores(
  onAbrir: (fila: Proveedor) => void,
  onEditar: (fila: Proveedor) => void,
  onEliminar: (fila: Proveedor) => void,
): DataTableColumn<Proveedor>[] {
  return [
    {
      id: "nombres",
      accessorFn: (row) => row.nombres,
      header: "Nombre",
      meta: { label: "NOMBRE", exportKey: "nombres" },
      cell: ({ row }) => celdaTexto(row.original.nombres),
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.identificacion,
      header: "Identificación",
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.identificacion),
    },
    {
      id: "correo",
      accessorFn: (row) => row.correo ?? "",
      header: "Correo",
      meta: { label: "CORREO", exportKey: "correo", normalCase: true },
      cell: ({ row }) => celdaTexto(row.original.correo),
    },
    {
      id: "telefono",
      accessorFn: (row) => row.telefono ?? "",
      header: "Teléfono",
      enableSorting: false,
      meta: { label: "TELÉFONO", exportKey: "telefono" },
      cell: ({ row }) => (row.original.telefono ? <WhatsappLink phone={row.original.telefono} /> : TEXTO_VACIO),
    },
    {
      id: "tipo_persona",
      accessorFn: (row) => etiquetaTipoPersona(row.tipoPersona),
      header: "Tipo",
      enableSorting: false,
      meta: { label: "TIPO", exportKey: "tipo_persona", normalCase: true },
      cell: ({ row }) => celdaTexto(etiquetaTipoPersona(row.original.tipoPersona)),
    },
    {
      id: "grupo",
      accessorFn: (row) => row.grupoProveedorNombre ?? "",
      header: "Grupo",
      enableSorting: false,
      meta: { label: "GRUPO", exportKey: "grupo" },
      cell: ({ row }) => celdaTexto(row.original.grupoProveedorNombre),
    },
    {
      id: "activo",
      accessorFn: (row) => row.activo,
      header: "Estado",
      meta: { label: "ESTADO", exportKey: "activo" },
      cell: ({ row }) => <StatusBadge active={row.original.activo} />,
    },
    {
      id: "creado_en",
      accessorFn: (row) => row.creadoEn ?? "",
      header: "Fecha",
      meta: { label: "FECHA", exportKey: "creado_en" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.creadoEn) || TEXTO_VACIO}</span>,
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
      id: "provincia",
      accessorFn: (row) => row.provinciaNombre ?? "",
      header: "Provincia",
      enableSorting: false,
      meta: { label: "PROVINCIA", exportKey: "provincia", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.provinciaNombre),
    },
    {
      id: "canton",
      accessorFn: (row) => row.cantonNombre ?? "",
      header: "Cantón",
      enableSorting: false,
      meta: { label: "CANTÓN", exportKey: "canton", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.cantonNombre),
    },
    {
      id: "parroquia",
      accessorFn: (row) => row.parroquiaNombre ?? "",
      header: "Parroquia",
      enableSorting: false,
      meta: { label: "PARROQUIA", exportKey: "parroquia", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.parroquiaNombre),
    },
    {
      id: "retenciones",
      accessorFn: (row) => formatRetentionsSummary(row.tiposRetencion),
      header: "Retenciones",
      enableSorting: false,
      meta: { label: "RETENCIONES", exportKey: "retenciones" },
      cell: ({ row }) =>
        row.original.tiposRetencion.length === 0 ? (
          TEXTO_VACIO
        ) : (
          <div className="flex max-w-[20rem] flex-wrap gap-1">
            {row.original.tiposRetencion.map((item) => (
              <Badge key={item.id} variant="secondary" className="font-normal">
                {formatRetentionsSummary([item])}
              </Badge>
            ))}
          </div>
        ),
    },
    {
      id: "notas",
      accessorFn: (row) => row.notas ?? "",
      header: "Notas",
      enableSorting: false,
      meta: { label: "NOTAS", exportKey: "notas", defaultHidden: true },
      cell: ({ row }) => celdaTexto(row.original.notas),
    },
    {
      id: "actualizado_en",
      accessorFn: (row) => row.actualizadoEn ?? "",
      header: "Actualizado",
      meta: { label: "ACTUALIZADO", exportKey: "actualizado_en", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.actualizadoEn) || TEXTO_VACIO}</span>,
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
