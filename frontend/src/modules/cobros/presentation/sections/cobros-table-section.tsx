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
import type { ClienteOpcionCobro, ConsultaCobros, EstadoCobro, FilaCobro, TotalesCobros } from "../../domain/entities";
import { ESTADO_COBRO_OPCIONES, estadoCobroInfo } from "../../domain/status";
import { COBROS_KEY } from "../../domain/query-keys";
import { COBROS_EXPORTAR_ENDPOINT, cobrosApi } from "../../infrastructure/cobros-api";

const TEXTO_VACIO = "—";

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoCobro | undefined {
  return ESTADO_COBRO_OPCIONES.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaCobros {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    estado: parseEstado(params.estado),
    clienteId: parseEntero(params.cliente_id),
    formaPagoId: parseEntero(params.forma_pago_id),
    cuentaBancariaId: parseEntero(params.cuenta_bancaria_id),
    fechaDesde: parseTexto(params.fecha_desde),
    fechaHasta: parseTexto(params.fecha_hasta),
  };
}

const clienteFilter: AsyncSelectFilterDef<ClienteOpcionCobro> = {
  type: "async-select",
  key: "cliente_id",
  label: "CLIENTE",
  fetcher: (search) => cobrosApi.buscarClientes(search),
  getValue: (cliente) => cliente.id,
  getLabel: (cliente) => `${cliente.identificacion} · ${cliente.nombre}`,
  queryKey: [COBROS_KEY, "filtro-clientes"],
  placeholder: "BUSCAR CLIENTE (3+ CARACTERES)…",
};

/** Campos del filtro avanzado: claves = lista blanca del backend de cobros. */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "NÚMERO", type: "number" },
  { key: "cliente_nombre", label: "CLIENTE", type: "text" },
  { key: "identificacion", label: "IDENTIFICACIÓN", type: "text" },
  { key: "fecha", label: "FECHA", type: "date" },
  { key: "total", label: "$ TOTAL", type: "number" },
  { key: "estado", label: "ESTADO", type: "enum", options: ESTADO_COBRO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "forma_pago", label: "FORMAS DE COBRO", type: "text" },
  { key: "cuenta_bancaria", label: "CUENTA BANCARIA", type: "text" },
  { key: "numero_documento", label: "DOCUMENTOS", type: "text" },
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

function pieCuenta(clave: keyof TotalesCobros) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

/** Número de cobro con ceros a la izquierda (9 dígitos, como el nombre del PDF). */
function numeroFormateado(numero: number): string {
  return String(numero).padStart(9, "0");
}

interface CobrosTableSectionProps {
  /** Botones extra de la barra (p. ej. NUEVO COBRO). */
  toolbarActions?: ReactNode;
  onAbrir: (fila: FilaCobro) => void;
}

/** Columnas de COBROS en el orden de la spec. Las columnas de dinero tienen pie de totales. */
function columnasCobros(onAbrir: (fila: FilaCobro) => void): DataTableColumn<FilaCobro>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numero,
      header: "NÚMERO",
      meta: { label: "NÚMERO", exportKey: "numero", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">TOTALES</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium tabular-nums">{numeroFormateado(row.original.numero)}</span>,
    },
    {
      id: "numero_cobro",
      accessorFn: (row) => row.numero,
      header: "NÚM. COBRO",
      enableSorting: false,
      meta: { label: "NÚM. COBRO", exportKey: "numero_cobro" },
      cell: ({ row }) => <span className="block text-right tabular-nums">{row.original.numero}</span>,
    },
    {
      id: "cliente",
      accessorFn: (row) => row.cliente.nombre,
      header: "CLIENTE",
      meta: { label: "CLIENTE", exportKey: "cliente" },
      cell: ({ row }) => celdaTexto(row.original.cliente.nombre),
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.cliente.identificacion,
      header: "IDENTIFICACIÓN",
      enableSorting: false,
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.cliente.identificacion),
    },
    {
      id: "codigo",
      accessorFn: (row) => row.cliente.id,
      header: "CÓD.",
      enableSorting: false,
      meta: { label: "CÓD.", exportKey: "codigo" },
      cell: ({ row }) => <span className="block text-right tabular-nums">{row.original.cliente.id}</span>,
    },
    {
      id: "correo",
      accessorFn: (row) => row.cliente.correo ?? "",
      header: "EMAIL",
      enableSorting: false,
      meta: { label: "EMAIL", exportKey: "correo" },
      cell: ({ row }) => celdaTexto(row.original.cliente.correo),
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
        const info = estadoCobroInfo(row.original.estado);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
      },
    },
    {
      id: "documentos",
      accessorFn: (row) => row.documentos,
      header: "VENTAS",
      enableSorting: false,
      meta: { label: "VENTAS", exportKey: "documentos" },
      cell: ({ row }) => celdaTexto(row.original.documentos),
    },
    {
      id: "formas",
      accessorFn: (row) => row.formas,
      header: "FORMAS DE COBRO",
      enableSorting: false,
      meta: { label: "FORMAS DE COBRO", exportKey: "formas" },
      cell: ({ row }) => celdaTexto(row.original.formas),
    },
    {
      id: "pagado",
      accessorFn: (row) => row.pagado,
      header: "$ COBRO",
      enableSorting: false,
      meta: { label: "$ COBRO", exportKey: "pagado", footer: pieCuenta("pagado") },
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
          <RowActions actions={[{ label: "VER", icon: EyeIcon, onClick: () => onAbrir(row.original) }]} />
        </div>
      ),
    },
  ];
}

/** Pestaña LISTADO de cobros: filtros rápidos, filtro avanzado, orden, columnas, export y pie de totales. */
export function CobrosTableSection({ toolbarActions, onAbrir }: Readonly<CobrosTableSectionProps>) {
  const columnas = useMemo(() => columnasCobros(onAbrir), [onAbrir]);

  const formas = useQuery({
    queryKey: [COBROS_KEY, "catalogo-formas"],
    queryFn: () => cobrosApi.listarFormasCobro(),
  });
  const cuentas = useQuery({
    queryKey: [COBROS_KEY, "catalogo-cuentas"],
    queryFn: () => cobrosApi.listarCuentasBancarias(),
  });

  const filtros: FilterDef[] = useMemo(
    () => [
      { type: "select", key: "estado", label: "ESTADO", options: ESTADO_COBRO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
      clienteFilter,
      {
        type: "select",
        key: "forma_pago_id",
        label: "FORMA DE COBRO",
        options: (formas.data ?? []).map((forma) => ({ value: String(forma.id), label: forma.nombre })),
      },
      {
        type: "select",
        key: "cuenta_bancaria_id",
        label: "CUENTA BANCARIA",
        options: (cuentas.data ?? []).map((cuenta) => ({
          value: String(cuenta.id),
          label: `${cuenta.banco ?? "SIN BANCO"} · ${cuenta.numero}`,
        })),
      },
      { type: "date", key: "fecha_desde", label: "FECHA DESDE" },
      { type: "date", key: "fecha_hasta", label: "FECHA HASTA" },
    ],
    [formas.data, cuentas.data],
  );

  const obtenerCobros = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<FilaCobro>> => {
      const listado = await cobrosApi.listarCobros(aConsulta(params));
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
    <DataTable<FilaCobro>
      tableId="cobros-listado"
      columns={columnas}
      filters={filtros}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[COBROS_KEY, "listado"]}
      fetcher={obtenerCobros}
      exportConfig={{ endpoint: COBROS_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="BUSCAR POR NÚMERO, CLIENTE O IDENTIFICACIÓN"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="SIN COBROS"
      emptyDescription="NO HAY COBROS QUE COINCIDAN CON LA BÚSQUEDA O LOS FILTROS."
    />
  );
}
