"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { FileDownIcon, FileUpIcon, KeyRoundIcon, SendIcon, Trash2Icon, UsersIcon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import {
  DataTable,
  type DataTableColumn,
  type DataTableQueryParams,
  type FilterDef,
  type PageResult,
} from "@/shared/components/data-table";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { formatearDinero } from "@/shared/lib/formato";
import type { ComprobanteListItem, EstadoComprobante, ResultadoCarga } from "../../domain/entities";
import { ESTADO_COMPROBANTE_INFO, ESTADO_COMPROBANTE_OPCIONES } from "../../domain/labels";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { useEliminarComprobante } from "../hooks/use-comprobantes";
import { useEnviarCompras } from "../hooks/use-enviar-compras";
import { JOBS_ACTIVOS_KEY, useJobsActivos } from "../hooks/use-import-job";
import { ClaveAccesoModal } from "../modals/clave-acceso-modal";
import { EliminarComprobanteConfirm } from "../modals/eliminar-comprobante-confirm";
import { EnviarComprasConfirm } from "../modals/enviar-compras-confirm";
import { ImportTxtModal } from "../modals/import-txt-modal";
import { ImportXmlModal } from "../modals/import-xml-modal";
import { ProveedorEdicionModal } from "../modals/proveedor-edicion-modal";
import { ProveedorRegistroModal } from "../modals/proveedor-registro-modal";
import { ProveedoresBatchModal } from "../modals/proveedores-batch-modal";
import { ComprobanteDetailDrawer } from "./comprobante-detail-drawer";
import { ImportProgressPanel } from "./import-progress-panel";
import { LoadResultsList } from "./load-results-list";

const FILTROS: FilterDef[] = [
  { type: "date", key: "fecha_desde", label: "Fecha desde" },
  { type: "date", key: "fecha_hasta", label: "Fecha hasta" },
  { type: "select", key: "estado", label: "Estado", options: ESTADO_COMPROBANTE_OPCIONES },
];

function textoParam(valor: DataTableQueryParams[string]): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function estadoParam(valor: DataTableQueryParams[string]): EstadoComprobante | undefined {
  return ESTADO_COMPROBANTE_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Tabla de comprobantes con selección múltiple, carga de TXT/XML/claves, proveedores y envío a Compras. */
export function ComprobantesTableSection() {
  const queryClient = useQueryClient();
  const eliminar = useEliminarComprobante();
  const enviar = useEnviarCompras();
  const jobsActivos = useJobsActivos();

  const [seleccion, setSeleccion] = useState<ReadonlySet<number>>(() => new Set());
  const [idsPagina, setIdsPagina] = useState<number[]>([]);
  const filasPorId = useRef(new Map<number, ComprobanteListItem>());
  // Ids de jobs vistos en la sesión: su panel sigue visible al completar.
  const [jobsSesion, setJobsSesion] = useState<ReadonlySet<number>>(() => new Set());
  const [jobsCerrados, setJobsCerrados] = useState<ReadonlySet<number>>(() => new Set());
  const [detalleId, setDetalleId] = useState<number | null>(null);
  const [txtAbierto, setTxtAbierto] = useState(false);
  const [xmlAbierto, setXmlAbierto] = useState(false);
  const [clavesAbierto, setClavesAbierto] = useState(false);
  const [proveedoresAbierto, setProveedoresAbierto] = useState(false);
  const [proveedorObjetivo, setProveedorObjetivo] = useState<ComprobanteListItem | null>(null);
  const [edicionProveedor, setEdicionProveedor] = useState<{ proveedorId: number; identificacion: string } | null>(null);
  const [envioAbierto, setEnvioAbierto] = useState(false);
  const [eliminarObjetivo, setEliminarObjetivo] = useState<ComprobanteListItem | null>(null);
  const [resultadosEnvio, setResultadosEnvio] = useState<ResultadoCarga[] | null>(null);

  useEffect(() => {
    const ids = (jobsActivos.data ?? []).map((job) => job.id);
    if (ids.length === 0) return;
    setJobsSesion((actual) => (ids.every((id) => actual.has(id)) ? actual : new Set([...actual, ...ids])));
  }, [jobsActivos.data]);

  const jobsVisibles = [...jobsSesion].filter((id) => !jobsCerrados.has(id));

  function agregarJob(jobId: number) {
    setJobsSesion((actual) => new Set(actual).add(jobId));
    void queryClient.invalidateQueries({ queryKey: JOBS_ACTIVOS_KEY });
  }

  function cerrarJob(jobId: number) {
    setJobsCerrados((actual) => new Set(actual).add(jobId));
  }

  function alternarUno(id: number) {
    setSeleccion((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(id)) siguiente.delete(id);
      else siguiente.add(id);
      return siguiente;
    });
  }

  const todaPaginaSeleccionada = idsPagina.length > 0 && idsPagina.every((id) => seleccion.has(id));

  function alternarPagina() {
    setSeleccion((actual) => {
      const siguiente = new Set(actual);
      if (todaPaginaSeleccionada) idsPagina.forEach((id) => siguiente.delete(id));
      else idsPagina.forEach((id) => siguiente.add(id));
      return siguiente;
    });
  }

  const obtenerListado = useCallback(async (params: DataTableQueryParams): Promise<PageResult<ComprobanteListItem>> => {
    const listado = await comprobantesApi.listar({
      page: params.page,
      size: params.size,
      fechaDesde: textoParam(params.fecha_desde),
      fechaHasta: textoParam(params.fecha_hasta),
      estado: estadoParam(params.estado),
      q: textoParam(params.search),
    });
    listado.items.forEach((fila) => filasPorId.current.set(fila.id, fila));
    setIdsPagina(listado.items.map((fila) => fila.id));
    return listado;
  }, []);

  const columnas: DataTableColumn<ComprobanteListItem>[] = [
    {
      id: "seleccion",
      accessorFn: (row) => row.id,
      header: () => <Checkbox checked={todaPaginaSeleccionada} onCheckedChange={alternarPagina} aria-label="Seleccionar página" />,
      cell: ({ row }) => (
        <Checkbox
          checked={seleccion.has(row.original.id)}
          onCheckedChange={() => alternarUno(row.original.id)}
          aria-label={`Seleccionar ${row.original.numeroDocumento}`}
        />
      ),
      enableSorting: false,
      meta: { label: "SELECCIÓN", hideable: false, exportable: false },
    },
    {
      id: "documento",
      accessorFn: (row) => row.numeroDocumento,
      header: "N° DOCUMENTO",
      enableSorting: false,
      meta: { label: "N° DOCUMENTO" },
    },
    {
      id: "tipo_compra",
      accessorFn: (row) => row.tipoCompra ?? "—",
      header: "TIPO COMPRA",
      enableSorting: false,
      meta: { label: "TIPO COMPRA" },
    },
    {
      id: "ruc_emisor",
      accessorFn: (row) => row.rucEmisor,
      header: "RUC EMISOR",
      enableSorting: false,
      cell: ({ row }) =>
        row.original.esProveedor && row.original.proveedorId !== null ? (
          <button
            type="button"
            className="chip chip--info cursor-pointer"
            title="Editar proveedor"
            onClick={() => setEdicionProveedor({ proveedorId: row.original.proveedorId as number, identificacion: row.original.rucEmisor })}
          >
            {row.original.rucEmisor}
          </button>
        ) : (
          <button
            type="button"
            className="chip chip--danger cursor-pointer"
            title="Registrar proveedor"
            onClick={() => setProveedorObjetivo(row.original)}
          >
            {row.original.rucEmisor}
          </button>
        ),
      meta: { label: "RUC EMISOR" },
    },
    {
      id: "razon_social",
      accessorFn: (row) => row.razonSocialEmisor,
      header: "RAZÓN SOCIAL",
      enableSorting: false,
      cell: ({ row }) => <span className="uppercase">{row.original.razonSocialEmisor || "—"}</span>,
      meta: { label: "RAZÓN SOCIAL" },
    },
    {
      id: "identificacion_receptor",
      accessorFn: (row) => row.identificacionReceptor,
      header: "IDENTIFICACIÓN RECEPTOR",
      enableSorting: false,
      meta: { label: "IDENTIFICACIÓN RECEPTOR" },
    },
    {
      id: "autorizacion",
      accessorFn: (row) => row.numeroAutorizacion,
      header: "N° AUTORIZACIÓN",
      enableSorting: false,
      cell: ({ row }) => (
        <button
          type="button"
          className="break-all text-left text-primary underline-offset-2 hover:underline"
          onClick={() => setDetalleId(row.original.id)}
        >
          {row.original.numeroAutorizacion}
        </button>
      ),
      meta: { label: "N° AUTORIZACIÓN" },
    },
    {
      id: "importe_total",
      accessorFn: (row) => row.importeTotal,
      header: "IMPORTE TOTAL",
      enableSorting: false,
      cell: ({ row }) => <span className="block text-right tabular-nums whitespace-nowrap">{formatearDinero(row.original.importeTotal)}</span>,
      meta: { label: "IMPORTE TOTAL" },
    },
    {
      id: "homologados",
      accessorFn: (row) => `${row.homologados}/${row.totalItems}`,
      header: "HOMOLOGADOS",
      enableSorting: false,
      meta: { label: "HOMOLOGADOS" },
    },
    {
      id: "estado",
      accessorFn: (row) => ESTADO_COMPROBANTE_INFO[row.estado].label,
      header: "ESTADO",
      enableSorting: false,
      cell: ({ row }) => <DocumentStatusChip tone={ESTADO_COMPROBANTE_INFO[row.original.estado].tone} label={ESTADO_COMPROBANTE_INFO[row.original.estado].label} />,
      meta: { label: "ESTADO" },
    },
    {
      id: "acciones",
      accessorFn: (row) => row.estado,
      header: "ACCIONES",
      enableSorting: false,
      cell: ({ row }) =>
        row.original.estado === "PENDIENTE" ? (
          <AppButton variant="ghost" size="sm" leftIcon={<Trash2Icon className="size-4" />} onClick={() => setEliminarObjetivo(row.original)}>
            Eliminar
          </AppButton>
        ) : null,
      meta: { label: "ACCIONES", exportable: false, hideable: false },
    },
  ];

  const barra = (
    <div className="flex flex-wrap items-center gap-2">
      <AppButton size="sm" variant="outline" leftIcon={<FileUpIcon className="size-4" />} onClick={() => setTxtAbierto(true)}>
        Cargar TXT
      </AppButton>
      <AppButton size="sm" variant="outline" leftIcon={<FileDownIcon className="size-4" />} onClick={() => setXmlAbierto(true)}>
        Cargar XML
      </AppButton>
      <AppButton size="sm" variant="outline" leftIcon={<KeyRoundIcon className="size-4" />} onClick={() => setClavesAbierto(true)}>
        Clave de acceso
      </AppButton>
      <AppButton size="sm" variant="outline" leftIcon={<UsersIcon className="size-4" />} onClick={() => setProveedoresAbierto(true)}>
        Proveedores
      </AppButton>
      <AppButton
        size="sm"
        disabled={seleccion.size === 0}
        leftIcon={<SendIcon className="size-4" />}
        onClick={() => setEnvioAbierto(true)}
      >
        {seleccion.size > 0 ? `Enviar a compras (${seleccion.size})` : "Enviar a compras"}
      </AppButton>
    </div>
  );

  const idsSeleccionados = Array.from(seleccion);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {jobsVisibles.map((jobId) => (
        <ImportProgressPanel key={jobId} jobId={jobId} onDismiss={cerrarJob} />
      ))}

      <DataTable<ComprobanteListItem>
        tableId="comprobantes-recibidos"
        urlPrefix="cr_"
        columns={columnas}
        filters={FILTROS}
        queryKey={[COMPROBANTES_KEY, "list"]}
        fetcher={obtenerListado}
        defaultPageSize={50}
        toolbarActions={barra}
        getRowId={(row) => String(row.id)}
        searchPlaceholder="Buscar por RUC, razón social, número o autorización"
        emptyTitle="Sin comprobantes recibidos"
        emptyDescription="Carga un TXT del SRI, uno o varios XML, o claves de acceso para empezar."
      />

      <ImportTxtModal open={txtAbierto} onClose={() => setTxtAbierto(false)} onCreado={agregarJob} />
      <ImportXmlModal open={xmlAbierto} onClose={() => setXmlAbierto(false)} />
      <ClaveAccesoModal open={clavesAbierto} onClose={() => setClavesAbierto(false)} />
      <ProveedoresBatchModal open={proveedoresAbierto} onClose={() => setProveedoresAbierto(false)} />

      {edicionProveedor ? (
        <ProveedorEdicionModal
          proveedorId={edicionProveedor.proveedorId}
          identificacion={edicionProveedor.identificacion}
          onClose={() => setEdicionProveedor(null)}
        />
      ) : null}

      {proveedorObjetivo ? (
        <ProveedorRegistroModal
          open
          identificacion={proveedorObjetivo.rucEmisor}
          razonSocial={proveedorObjetivo.razonSocialEmisor}
          onClose={() => setProveedorObjetivo(null)}
        />
      ) : null}

      <EnviarComprasConfirm
        open={envioAbierto}
        cantidad={idsSeleccionados.length}
        cargando={enviar.isPending}
        onOpenChange={setEnvioAbierto}
        onConfirm={() =>
          enviar.mutate(idsSeleccionados, {
            onSuccess: (resultados) => {
              setEnvioAbierto(false);
              setSeleccion(new Set());
              setResultadosEnvio(
                resultados.map((fila) => ({
                  referencia: filasPorId.current.get(fila.id)?.numeroDocumento ?? String(fila.id),
                  estado: fila.ok ? "CREADO" : "ERROR",
                  motivo: fila.motivo,
                  id: fila.id,
                })),
              );
            },
          })
        }
      />

      {resultadosEnvio ? (
        <AppModal
          open
          onOpenChange={(abierto) => {
            if (!abierto) setResultadosEnvio(null);
          }}
          title="Resultado del envío a compras"
          description="Resultado por comprobante."
          size="md"
          footer={
            <AppButton type="button" className="ml-auto" onClick={() => setResultadosEnvio(null)}>
              Cerrar
            </AppButton>
          }
        >
          <LoadResultsList resultados={resultadosEnvio} />
        </AppModal>
      ) : null}

      <EliminarComprobanteConfirm
        open={eliminarObjetivo !== null}
        numeroDocumento={eliminarObjetivo?.numeroDocumento ?? ""}
        cargando={eliminar.isPending}
        onOpenChange={(abierto) => {
          if (!abierto) setEliminarObjetivo(null);
        }}
        onConfirm={() => {
          if (eliminarObjetivo === null) return;
          const id = eliminarObjetivo.id;
          eliminar.mutate(id, {
            onSuccess: () => setSeleccion((actual) => new Set([...actual].filter((sel) => sel !== id))),
            onSettled: () => setEliminarObjetivo(null),
          });
        }}
      />

      <ComprobanteDetailDrawer id={detalleId} open={detalleId !== null} onClose={() => setDetalleId(null)} />
    </div>
  );
}
