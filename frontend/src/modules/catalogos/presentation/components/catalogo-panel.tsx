"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PencilIcon, PlusIcon, PowerIcon, Trash2Icon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import type { AppModalSize } from "@/shared/components/app-modal";
import {
  DataTable,
  RowActions,
  type DataTableColumn,
  type DataTableQueryParams,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { RegistroCatalogo } from "@/modules/catalogos/domain/entities";
import type { RecursoCatalogo } from "@/modules/catalogos/infrastructure/catalogos-api";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { CatalogoDetalleDrawer, type CampoDetalle } from "./catalogo-detalle-drawer";
import { CatalogoFormModal } from "./catalogo-form-modal";
import { columnasAuditoria } from "./columna-catalogo";
import { camposFiltro as unirCamposFiltro } from "./filtros-catalogo";

export interface FormularioCatalogoProps<T extends RegistroCatalogo, I> {
  formId: string;
  registro: T | null;
  onSubmit: (input: I) => void;
}

export interface CatalogoPanelProps<T extends RegistroCatalogo, I> {
  /** Identificador de la tabla (preferencias de columnas). */
  tableId: string;
  /** Prefijo de parámetros de URL cuando hay varios paneles en la misma página. */
  urlPrefix?: string;
  /** Nombre singular en MAYÚSCULAS, p. ej. "TIPO DE CRÉDITO". */
  etiqueta: string;
  recurso: RecursoCatalogo<T, I>;
  /** Columnas del listado. El id de cada columna es el campo del backend (orden). */
  columnas: DataTableColumn<T>[];
  /** Campos propios del catálogo para el filtro avanzado (los comunes se agregan solos). */
  camposFiltro: AdvancedFilterField[];
  /** Agrega la columna ACCIONES con EDITAR, ACTIVAR/DESACTIVAR y ELIMINAR por fila. */
  conAcciones?: boolean;
  campos: (registro: T) => CampoDetalle[];
  nombreRegistro: (registro: T) => string;
  formulario: (props: FormularioCatalogoProps<T, I>) => ReactNode;
  tamanoModal?: AppModalSize;
  /** Registros protegidos (p. ej. del sistema): solo admiten EDITAR, sin activar/desactivar ni eliminar. */
  protegido?: (registro: T) => boolean;
  /** Aviso que se muestra en el drawer de un registro protegido. */
  avisoProtegido?: string;
}

function mensajeError(error: unknown, respaldo: string): string {
  const texto = error instanceof ApiError ? error.message : respaldo;
  return aMayusculas(texto) ?? respaldo;
}

/**
 * Panel genérico de un catálogo: pestañas LISTADO y AUDITORÍA, filtro avanzado, orden,
 * exportación, detalle en drawer, alta y edición en modal, y eliminación con confirmación.
 */
export function CatalogoPanel<T extends RegistroCatalogo, I>({
  tableId,
  urlPrefix,
  etiqueta,
  recurso,
  columnas,
  camposFiltro,
  conAcciones = false,
  campos,
  nombreRegistro,
  formulario,
  tamanoModal = "md",
  protegido,
  avisoProtegido,
}: CatalogoPanelProps<T, I>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const clave = ["catalogos", recurso.ruta] as const;
  const filtroAvanzado = { fields: unirCamposFiltro(camposFiltro) };

  const [vista, setVista] = useState<"listado" | "auditoria">("listado");
  const [idSeleccionado, setIdSeleccionado] = useState<number | null>(null);
  const [drawerAbierto, setDrawerAbierto] = useState(false);
  const [modo, setModo] = useState<"crear" | "editar" | null>(null);
  const [confirmarAbierto, setConfirmarAbierto] = useState(false);

  const detalle = useQuery({
    queryKey: [...clave, "detalle", idSeleccionado],
    queryFn: () => {
      if (idSeleccionado === null) throw new Error("SIN REGISTRO SELECCIONADO");
      return recurso.obtener(token, idSeleccionado);
    },
    enabled: idSeleccionado !== null && token !== "",
  });

  const registro = detalle.data;
  const modalAbierto = modo === "crear" || (modo === "editar" && registro !== undefined);

  function invalidar() {
    return queryClient.invalidateQueries({ queryKey: clave });
  }

  async function obtenerListado(params: DataTableQueryParams): Promise<PageResult<T>> {
    const pagina = await recurso.listar(token, {
      page: params.page,
      size: params.size,
      search: params.search,
      sort: params.sort,
      filters: params.filters,
    });
    return { items: pagina.items, total: pagina.total, page: pagina.page, size: pagina.size };
  }

  async function obtenerAuditoria(params: DataTableQueryParams): Promise<PageResult<T>> {
    const pagina = await recurso.listarAuditoria(token, {
      page: params.page,
      size: params.size,
      search: params.search,
      sort: params.sort,
      filters: params.filters,
    });
    return { items: pagina.items, total: pagina.total, page: pagina.page, size: pagina.size };
  }

  const guardar = useMutation({
    mutationFn: (args: { id: number | null; input: I }) =>
      args.id === null ? recurso.crear(token, args.input) : recurso.actualizar(token, args.id, args.input),
  });

  const cambiarEstado = useMutation({
    mutationFn: (args: { id: number; activo: boolean }) => recurso.cambiarEstado(token, args.id, args.activo),
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => recurso.eliminar(token, id),
  });

  function manejarGuardar(input: I) {
    const id = modo === "editar" && registro ? registro.id : null;
    guardar.mutate(
      { id, input },
      {
        onSuccess: () => {
          toast.success(aMayusculas(id === null ? `${etiqueta} creado` : `${etiqueta} actualizado`) ?? "");
          setModo(null);
          void invalidar();
        },
        onError: (error) => toast.error(mensajeError(error, "No se pudo guardar")),
      },
    );
  }

  function manejarEstado(objetivo: T) {
    cambiarEstado.mutate(
      { id: objetivo.id, activo: !objetivo.activo },
      {
        onSuccess: (actualizado) => {
          toast.success(aMayusculas(`${etiqueta} ${actualizado.activo ? "Activado" : "Desactivado"}`) ?? "");
          void invalidar();
        },
        onError: (error) => toast.error(mensajeError(error, "No se pudo cambiar el estado")),
      },
    );
  }

  function confirmarEliminar() {
    if (idSeleccionado === null) return;
    const eliminado = idSeleccionado;
    eliminar.mutate(eliminado, {
      onSuccess: () => {
        toast.success(aMayusculas(`${etiqueta} eliminado`) ?? "");
        setConfirmarAbierto(false);
        setIdSeleccionado(null);
        // El registro ya no existe en el listado: se descarta su detalle en caché antes de refrescar.
        queryClient.removeQueries({ queryKey: [...clave, "detalle", eliminado] });
        void invalidar();
      },
      onError: (error) => {
        toast.error(mensajeError(error, "No se pudo eliminar"));
        setConfirmarAbierto(false);
      },
    });
  }

  const columnaAcciones: DataTableColumn<T> = {
    id: "acciones",
    header: "ACCIONES",
    enableSorting: false,
    meta: { label: "ACCIONES", hideable: false, exportable: false },
    cell: ({ row }) => {
      const editar = {
        label: "Editar",
        icon: PencilIcon,
        onClick: () => {
          setIdSeleccionado(row.original.id);
          setModo("editar");
        },
      };
      const acciones = protegido?.(row.original)
        ? [editar]
        : [
            editar,
            {
              label: row.original.activo ? "Desactivar" : "Activar",
              icon: PowerIcon,
              onClick: () => manejarEstado(row.original),
            },
            {
              label: "Eliminar",
              icon: Trash2Icon,
              tone: "danger" as const,
              onClick: () => {
                setIdSeleccionado(row.original.id);
                setConfirmarAbierto(true);
              },
            },
          ];
      return (
        <div onClick={(event) => event.stopPropagation()}>
          <RowActions actions={acciones} />
        </div>
      );
    },
  };

  const columnasListado = conAcciones ? [...columnas, columnaAcciones] : columnas;
  const columnasHistorial = columnasAuditoria<T>(etiqueta, nombreRegistro);
  const tituloDetalle = registro ? (aMayusculas(nombreRegistro(registro)) ?? "") : etiqueta;
  const prefijoAuditoria = `${urlPrefix ?? ""}a_`;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">Listado</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <DataTable<T>
            tableId={tableId}
            urlPrefix={urlPrefix}
            columns={columnasListado}
            advancedFilter={filtroAvanzado}
            queryKey={clave}
            fetcher={obtenerListado}
            exportConfig={{ endpoint: `${recurso.ruta}/exportar`, formatParam: "formato" }}
            getRowId={(row) => String(row.id)}
            uppercaseSearch
            searchPlaceholder="Buscar"
            emptyTitle="Sin registros"
            onRowClick={(row) => {
              setIdSeleccionado(row.id);
              setDrawerAbierto(true);
            }}
            toolbarActions={
              <AppButton
                leftIcon={<PlusIcon className="h-4 w-4" />}
                onClick={() => {
                  setIdSeleccionado(null);
                  setModo("crear");
                }}
              >
                NUEVO {etiqueta}
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <DataTable<T>
            tableId={`${tableId}-auditoria`}
            urlPrefix={prefijoAuditoria}
            columns={columnasHistorial}
            advancedFilter={filtroAvanzado}
            queryKey={[...clave, "auditoria"]}
            fetcher={obtenerAuditoria}
            getRowId={(row) => String(row.id)}
            uppercaseSearch
            searchPlaceholder="Buscar"
            emptyTitle="Sin registros"
          />
        </TabsContent>
      </Tabs>

      <CatalogoDetalleDrawer
        abierto={drawerAbierto && idSeleccionado !== null}
        onCerrar={() => setDrawerAbierto(false)}
        titulo={tituloDetalle}
        descripcion={etiqueta}
        registro={registro}
        cargando={detalle.isPending && idSeleccionado !== null}
        error={detalle.isError ? mensajeError(detalle.error, "No se pudo cargar el registro") : null}
        campos={campos}
        cambiandoEstado={cambiarEstado.isPending}
        protegido={registro && protegido ? protegido(registro) : false}
        avisoProtegido={avisoProtegido}
        onEditar={() => {
          setDrawerAbierto(false);
          setModo("editar");
        }}
        onCambiarEstado={() => {
          if (registro) manejarEstado(registro);
        }}
        onEliminar={() => {
          setDrawerAbierto(false);
          setConfirmarAbierto(true);
        }}
      />

      <CatalogoFormModal
        abierto={modalAbierto}
        onCerrar={() => setModo(null)}
        titulo={modo === "editar" ? `Editar ${etiqueta}` : `Nuevo ${etiqueta}`}
        formId={`formulario-${tableId}`}
        guardando={guardar.isPending}
        tamano={tamanoModal}
      >
        {modalAbierto
          ? formulario({
              formId: `formulario-${tableId}`,
              registro: modo === "editar" ? (registro ?? null) : null,
              onSubmit: manejarGuardar,
            })
          : null}
      </CatalogoFormModal>

      <AppConfirmDialog
        open={confirmarAbierto}
        onOpenChange={(siguiente) => {
          if (!siguiente) setConfirmarAbierto(false);
        }}
        title={`Eliminar ${etiqueta}`}
        description={aMayusculas(
          registro
            ? `¿seguro que desea eliminar ${nombreRegistro(registro)}? El registro dejará de listarse.`
            : "¿seguro que desea eliminar el registro? dejará de listarse.",
        ) ?? ""}
        confirmLabel="Eliminar"
        tone="danger"
        loading={eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}
