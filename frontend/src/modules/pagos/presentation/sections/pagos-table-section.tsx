"use client";

import { useQuery } from "@tanstack/react-query";
import { EyeIcon } from "lucide-react";
import { useCallback, useMemo, type ReactNode } from "react";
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
import { formatearDinero, formatearFecha, formatearFechaHora } from "@/shared/lib/formato";
import type { ConsultaPagos, EstadoPago, FilaPago, ProveedorOpcionPago, TotalesPagos } from "../../domain/entities";
import { ESTADO_PAGO_OPCIONES, estadoPagoInfo } from "../../domain/status";
import { PAGOS_KEY } from "../../domain/query-keys";
import { PAGOS_EXPORTAR_ENDPOINT, pagosApi } from "../../infrastructure/pagos-api";

const TEXTO_VACIO = "—";

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoPago | undefined {
  return ESTADO_PAGO_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaPagos {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    estado: parseEstado(params.estado),
    proveedorId: parseEntero(params.proveedor_id),
    formaPagoId: parseEntero(params.forma_pago_id),
    cuentaBancariaId: parseEntero(params.cuenta_bancaria_id),
    fechaDesde: parseTexto(params.fecha_desde),
    fechaHasta: parseTexto(params.fecha_hasta),
  };
}

const proveedorFilter: AsyncSelectFilterDef<ProveedorOpcionPago> = {
  type: "async-select",
  key: "proveedor_id",
  label: "Proveedor",
  fetcher: (search) => pagosApi.buscarProveedores(search),
  getValue: (proveedor) => proveedor.id,
  getLabel: (proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`,
  queryKey: [PAGOS_KEY, "filtro-proveedores"],
  placeholder: "Buscar proveedor (3+ caracteres)…",
};

/** Campos del filtro avanzado: claves = lista blanca del backend de pagos. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "Número", type: "number" },
  { key: "proveedor_nombre", label: "Proveedor", type: "text" },
  { key: "identificacion", label: "Identificación", type: "text" },
  { key: "fecha", label: "Fecha", type: "date" },
  { key: "total", label: "$ total", type: "number" },
  { key: "estado", label: "Estado", type: "enum", options: ESTADO_PAGO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "forma_pago", label: "Formas de pago", type: "text" },
  { key: "cuenta_bancaria", label: "Cuenta bancaria", type: "text" },
  { key: "numero_documento", label: "Documentos", type: "text" },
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

function pieCuenta(clave: keyof TotalesPagos) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

/** Número de pago con ceros a la izquierda (9 dígitos, como el nombre del PDF). */
function numeroFormateado(numero: number): string {
  return String(numero).padStart(9, "0");
}

interface PagosTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVO PAGO). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: FilaPago) => void;
}

/** Columnas de PAGOS en el orden de la spec. Las columnas de dinero tienen pie de totales. */
function columnasPagos(onAbrir: (fila: FilaPago) => void): DataTableColumn<FilaPago>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numero,
      header: "NÚMERO",
      meta: { label: "NÚMERO", exportKey: "numero", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">Totales</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium tabular-nums">{numeroFormateado(row.original.numero)}</span>,
    },
    {
      id: "numero_pago",
      accessorFn: (row) => row.numero,
      header: "NÚM. PAGO",
      enableSorting: false,
      meta: { label: "NÚM. PAGO", exportKey: "numero_pago" },
      cell: ({ row }) => <span className="block text-right tabular-nums">{row.original.numero}</span>,
    },
    {
      id: "proveedor",
      accessorFn: (row) => row.proveedor.nombre,
      header: "PROVEEDOR",
      meta: { label: "PROVEEDOR", exportKey: "proveedor" },
      cell: ({ row }) => celdaTexto(row.original.proveedor.nombre),
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.proveedor.identificacion,
      header: "IDENTIFICACIÓN",
      enableSorting: false,
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.proveedor.identificacion),
    },
    {
      id: "correo",
      accessorFn: (row) => row.proveedor.correo ?? "",
      header: "EMAIL",
      enableSorting: false,
      meta: { label: "EMAIL", exportKey: "correo" },
      cell: ({ row }) => celdaTexto(row.original.proveedor.correo),
    },
    {
      id: "fecha",
      accessorFn: (row) => row.fecha,
      header: "FECHA",
      meta: { label: "FECHA", exportKey: "fecha" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fecha) || TEXTO_VACIO}</span>,
    },
    {
      id: "estado",
      accessorFn: (row) => row.estado,
      header: "ESTADO",
      meta: { label: "ESTADO", exportKey: "estado" },
      cell: ({ row }) => {
        const info = estadoPagoInfo(row.original.estado);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
      },
    },
    {
      id: "documentos",
      accessorFn: (row) => row.documentos,
      header: "DOCUMENTOS",
      enableSorting: false,
      meta: { label: "DOCUMENTOS", exportKey: "documentos" },
      cell: ({ row }) => celdaTexto(row.original.documentos),
    },
    {
      id: "formas",
      accessorFn: (row) => row.formas,
      header: "FORMAS DE PAGO",
      enableSorting: false,
      meta: { label: "FORMAS DE PAGO", exportKey: "formas" },
      cell: ({ row }) => celdaTexto(row.original.formas),
    },
    {
      id: "pagado",
      accessorFn: (row) => row.pagado,
      header: "$ PAGO",
      enableSorting: false,
      meta: { label: "$ PAGO", exportKey: "pagado", footer: pieCuenta("pagado") },
      cell: ({ row }) => celdaMonto(row.original.pagado),
    },
    {
      id: "retencion",
      accessorFn: (row) => row.retencion,
      header: "$ RETENCIONES",
      enableSorting: false,
      meta: { label: "$ RETENCIONES", exportKey: "retencion", footer: pieCuenta("retencion") },
      cell: ({ row }) => celdaMonto(row.original.retencion),
    },
    {
      id: "total",
      accessorFn: (row) => row.total,
      header: "$ TOTAL",
      meta: { label: "$ TOTAL", exportKey: "total", footer: pieCuenta("total") },
      cell: ({ row }) => celdaMonto(row.original.total),
    },
    {
      id: "usuario_ingreso",
      accessorFn: (row) => row.creadoPor ?? "",
      header: "USUARIO INGRESO",
      enableSorting: false,
      meta: { label: "USUARIO INGRESO", exportKey: "usuario_ingreso" },
      cell: ({ row }) => celdaTexto(row.original.creadoPor),
    },
    {
      id: "usuario_procesa",
      accessorFn: (row) => row.procesadoPor ?? "",
      header: "USUARIO PROCESA",
      enableSorting: false,
      meta: { label: "USUARIO PROCESA", exportKey: "usuario_procesa" },
      cell: ({ row }) => celdaTexto(row.original.procesadoPor),
    },
    {
      id: "fecha_ingreso",
      accessorFn: (row) => formatearFechaHora(row.creadoEn),
      header: "FECHA INGRESO",
      enableSorting: false,
      meta: { label: "FECHA INGRESO", exportKey: "fecha_ingreso" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.creadoEn) || TEXTO_VACIO}</span>,
    },
    {
      id: "fecha_procesa",
      accessorFn: (row) => formatearFechaHora(row.procesadoEn),
      header: "FECHA PROCESA",
      enableSorting: false,
      meta: { label: "FECHA PROCESA", exportKey: "fecha_procesa" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFechaHora(row.original.procesadoEn) || TEXTO_VACIO}</span>,
    },
    {
      id: "referencia",
      accessorFn: (row) => row.descripcion ?? "",
      header: "REFERENCIA",
      enableSorting: false,
      meta: { label: "REFERENCIA", exportKey: "referencia" },
      cell: ({ row }) => celdaTexto(row.original.descripcion),
    },
    {
      id: "acciones",
      header: "ACCIONES",
      enableSorting: false,
      meta: { label: "ACCIONES", hideable: false, exportable: false },
      cell: ({ row }) => (
        <div onClick={(event) => event.stopPropagation()}>
          <RowActions actions={[{ label: "Ver", icon: EyeIcon, onClick: () => onAbrir(row.original) }]} />
        </div>
      ),
    },
  ];
}

/** Pestaña LISTADO de pagos: filtros rápidos, filtro avanzado, orden, columnas, export y pie de totales. */
export function PagosTableSection({ toolbarActions, onAbrir }: Readonly<PagosTableSectionProps>) {
  const columnas = useMemo(() => columnasPagos(onAbrir), [onAbrir]);

  const formas = useQuery({
    queryKey: [PAGOS_KEY, "catalogo-formas"],
    queryFn: () => pagosApi.listarFormasPago(),
  });
  const cuentas = useQuery({
    queryKey: [PAGOS_KEY, "catalogo-cuentas"],
    queryFn: () => pagosApi.listarCuentasBancarias(),
  });

  const filtros: FilterDef[] = useMemo(
    () => [
      { type: "select", key: "estado", label: "Estado", options: ESTADO_PAGO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
      proveedorFilter,
      {
        type: "select",
        key: "forma_pago_id",
        label: "Forma de pago",
        options: (formas.data ?? []).map((forma) => ({ value: String(forma.id), label: forma.nombre })),
      },
      {
        type: "select",
        key: "cuenta_bancaria_id",
        label: "Cuenta bancaria",
        options: (cuentas.data ?? []).map((cuenta) => ({
          value: String(cuenta.id),
          label: `${cuenta.banco ?? "Sin banco"} · ${cuenta.numero}`,
        })),
      },
      { type: "date", key: "fecha_desde", label: "Fecha desde" },
      { type: "date", key: "fecha_hasta", label: "Fecha hasta" },
    ],
    [formas.data, cuentas.data],
  );

  const obtenerPagos = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaPago>> => {
      const listado = await pagosApi.listarPagos(aConsulta(params));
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
    <DataTable<FilaPago>
      tableId="pagos-listado"
      columns={columnas}
      filters={filtros}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[PAGOS_KEY, "listado"]}
      fetcher={obtenerPagos}
      exportConfig={{ endpoint: PAGOS_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por número, proveedor o identificación"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin pagos"
      emptyDescription="No hay pagos que coincidan con la búsqueda o los filtros."
    />
  );
}
