"use client";

import { BanIcon, EyeIcon, FileTextIcon, PencilIcon, PlusIcon, SendIcon, Trash2Icon } from "lucide-react";
import { useCallback, useMemo, useRef, type ReactNode } from "react";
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
import { AppButton } from "@/shared/components/app-button";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { listarClientes } from "@/modules/clientes/infrastructure/clientes-api";
import type { Cliente } from "@/modules/clientes/domain/entities";
import { etiquetaEstado, nombreCliente, numeroAutorizacionSri, type EstadoFactura, type Factura } from "@/modules/facturacion/domain/entities";
import { FACTURACION_KEY } from "@/modules/facturacion/domain/query-keys";
import { listarFacturas, type FiltrosFactura } from "@/modules/facturacion/infrastructure/facturacion-api";
import { ChipEstado } from "@/modules/facturacion/presentation/components/chip-estado";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";

/** Endpoint de exportación del listado (Excel / PDF con los filtros y columnas actuales). */
export const FACTURAS_EXPORTAR_ENDPOINT = "/facturas/exportar";

const TEXTO_VACIO = "—";

const ESTADOS_FILTRO: { value: EstadoFactura; label: string }[] = [
  { value: "BORRADOR", label: "Borrador" },
  { value: "PENDIENTE_AUTORIZACION", label: "Pendiente" },
  { value: "AUTORIZADA", label: "Autorizada" },
  { value: "RECHAZADA", label: "Rechazada" },
  { value: "CANCELADA", label: "Cancelada" },
];

const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "Número", type: "text" },
  { key: "clave_acceso", label: "Clave de acceso", type: "text" },
  {
    key: "estado",
    label: "Estado",
    type: "enum",
    options: [
      { value: "BORRADOR", label: "Borrador" },
      { value: "ENVIADA", label: "Enviada" },
      { value: "PENDIENTE_AUTORIZACION", label: "Pendiente" },
      { value: "AUTORIZADA", label: "Autorizada" },
      { value: "RECHAZADA", label: "Rechazada" },
      { value: "CANCELADA", label: "Cancelada" },
    ],
  },
  {
    key: "tipo_receptor",
    label: "Tipo de receptor",
    type: "enum",
    options: [
      { value: "cliente", label: "Cliente" },
      { value: "consumidor_final", label: "Consumidor final" },
    ],
  },
  { key: "cliente", label: "Cliente", type: "text" },
  { key: "identificacion", label: "Identificación", type: "text" },
  { key: "fecha_emision", label: "Fecha de emisión", type: "date" },
  { key: "fecha_vencimiento", label: "Fecha de vencimiento", type: "date" },
  { key: "subtotal", label: "Subtotal", type: "number" },
  { key: "iva", label: "IVA", type: "number" },
  { key: "total", label: "Total", type: "number" },
  { key: "creado_en", label: "Creado en", type: "date" },
];

/** Filtro de cliente: buscador remoto con el token de la sesión (se fija dentro de la sección). */
function crearClienteFilter(token: string): AsyncSelectFilterDef<Cliente> {
  return {
    type: "async-select",
    key: "cliente_id",
    label: "Cliente",
    fetcher: async (texto) => {
      const lista = await listarClientes(token, { page: 1, size: 20, search: texto || undefined, activo: true });
      return lista.data;
    },
    getValue: (cliente) => cliente.id,
    getLabel: (cliente) => `${cliente.identificacion} · ${cliente.nombres || cliente.razonSocial || ""}`,
    queryKey: [FACTURACION_KEY, "filtro-clientes"],
    placeholder: "Buscar cliente (3+ caracteres)…",
  };
}

function crearFiltros(token: string): FilterDef[] {
  return [
    { type: "select", key: "estado", label: "Estado", options: ESTADOS_FILTRO },
    crearClienteFilter(token),
    { type: "date", key: "fecha_desde", label: "Emisión desde" },
    { type: "date", key: "fecha_hasta", label: "Emisión hasta" },
  ];
}

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseEstado(valor: string | number | undefined): EstadoFactura | undefined {
  return ESTADOS_FILTRO.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla en el filtro tipado del API de facturas. */
function aFiltros(params: DataTableQueryParams): FiltrosFactura {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    estado: parseEstado(params.estado),
    cliente_id: parseEntero(params.cliente_id),
    fecha_desde: parseTexto(params.fecha_desde),
    fecha_hasta: parseTexto(params.fecha_hasta),
  };
}

function pieMonto(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearDinero(valor ?? 0)}</span>;
}

function celdaMonto(valor: number) {
  return <span className="block text-right tabular-nums whitespace-nowrap">{formatearDinero(valor)}</span>;
}

function pieCuenta(clave: string) {
  return (summary: Record<string, number> | undefined) => pieMonto(summary?.[clave]);
}

export interface FacturasTableSectionProps {
  enviandoId: number | null;
  onNueva: () => void;
  onReporte: (params: DataTableQueryParams) => void;
  generandoReporte: boolean;
  onAbrir: (fila: Factura) => void;
  onEditar: (fila: Factura) => void;
  onEnviar: (fila: Factura) => void;
  onEliminar: (fila: Factura) => void;
  onCancelar: (fila: Factura) => void;
  onDescargarPdf: (fila: Factura) => void;
}

/** Columnas de FACTURACIÓN. El id de las columnas ordenables es la clave de orden del backend. */
function columnasFacturas(
  enviandoId: number | null,
  acciones: Pick<FacturasTableSectionProps, "onAbrir" | "onEditar" | "onEnviar" | "onEliminar" | "onCancelar" | "onDescargarPdf">,
): DataTableColumn<Factura>[] {
  return [
    {
      id: "numero",
      accessorFn: (row) => row.numero,
      header: "NÚMERO",
      meta: { label: "NÚMERO", exportKey: "numero", hideable: false, footer: () => <span className="font-semibold whitespace-nowrap">Totales</span> },
      cell: ({ row }) => <span className="whitespace-nowrap font-medium">{row.original.numero}</span>,
    },
    {
      id: "cliente",
      accessorFn: (row) => nombreCliente(row),
      header: "CLIENTE",
      meta: { label: "CLIENTE", exportKey: "cliente" },
      cell: ({ row }) => <span className="whitespace-nowrap">{nombreCliente(row.original)}</span>,
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.clienteIdentificacion ?? "",
      header: "IDENTIFICACIÓN",
      meta: { label: "IDENTIFICACIÓN", exportKey: "cliente_identificacion" },
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.tipoReceptor === "consumidor_final" ? "9999999999999" : row.original.clienteIdentificacion || TEXTO_VACIO}
        </span>
      ),
    },
    {
      id: "estado",
      accessorFn: (row) => etiquetaEstado(row.estado),
      header: "ESTADO",
      meta: { label: "ESTADO", exportKey: "estado" },
      cell: ({ row }) => <ChipEstado estado={row.original.estado} enviando={enviandoId === row.original.id} />,
    },
    {
      id: "fecha_emision",
      accessorFn: (row) => row.fechaEmision,
      header: "FECHA EMISIÓN",
      meta: { label: "FECHA EMISIÓN", exportKey: "fecha_emision" },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaEmision) || TEXTO_VACIO}</span>,
    },
    {
      id: "fecha_vencimiento",
      accessorFn: (row) => row.fechaVencimiento ?? "",
      header: "FECHA VENCIMIENTO",
      enableSorting: false,
      meta: { label: "FECHA VENCIMIENTO", exportKey: "fecha_vencimiento", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{formatearFecha(row.original.fechaVencimiento) || TEXTO_VACIO}</span>,
    },
    {
      id: "forma_pago",
      accessorFn: (row) => row.formaPagoNombre ?? "",
      header: "FORMA DE PAGO",
      enableSorting: false,
      meta: { label: "FORMA DE PAGO", exportKey: "forma_pago" },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.formaPagoNombre || TEXTO_VACIO}</span>,
    },
    {
      id: "tipo_receptor",
      accessorFn: (row) => row.tipoReceptor,
      header: "TIPO DE RECEPTOR",
      enableSorting: false,
      meta: { label: "TIPO DE RECEPTOR", exportKey: "tipo_receptor", defaultHidden: true, normalCase: true },
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.tipoReceptor === "consumidor_final" ? "Consumidor final" : "Cliente"}</span>,
    },
    {
      id: "subtotal",
      accessorFn: (row) => row.subtotal,
      header: "SUBTOTAL",
      meta: { label: "SUBTOTAL", exportKey: "subtotal", footer: pieCuenta("subtotal") },
      cell: ({ row }) => celdaMonto(row.original.subtotal),
    },
    {
      id: "iva15",
      accessorFn: (row) => row.iva15,
      header: "IVA 15%",
      enableSorting: false,
      meta: { label: "IVA 15%", exportable: false, footer: pieCuenta("iva15") },
      cell: ({ row }) => celdaMonto(row.original.iva15),
    },
    {
      id: "iva5",
      accessorFn: (row) => row.iva5,
      header: "IVA 5%",
      enableSorting: false,
      meta: { label: "IVA 5%", exportable: false, footer: pieCuenta("iva5") },
      cell: ({ row }) => celdaMonto(row.original.iva5),
    },
    {
      id: "iva0",
      accessorFn: (row) => row.iva0,
      header: "IVA 0%",
      enableSorting: false,
      meta: { label: "IVA 0%", exportable: false, footer: pieCuenta("iva0") },
      cell: ({ row }) => celdaMonto(row.original.iva0),
    },
    {
      id: "iva",
      accessorFn: (row) => row.iva15 + row.iva5,
      header: "IVA",
      enableSorting: false,
      meta: { label: "IVA", exportKey: "iva", defaultHidden: true, footer: pieCuenta("iva") },
      cell: ({ row }) => celdaMonto(row.original.iva15 + row.original.iva5),
    },
    {
      id: "descuento",
      accessorFn: (row) => row.descuento,
      header: "DESCUENTO",
      enableSorting: false,
      meta: { label: "DESCUENTO", exportKey: "descuento", defaultHidden: true },
      cell: ({ row }) => celdaMonto(row.original.descuento),
    },
    {
      id: "total",
      accessorFn: (row) => row.total,
      header: "TOTAL",
      meta: { label: "TOTAL", exportKey: "total", footer: pieCuenta("total") },
      cell: ({ row }) => celdaMonto(row.original.total),
    },
    {
      id: "clave_acceso",
      accessorFn: (row) => row.claveAcceso ?? "",
      header: "CLAVE DE ACCESO",
      enableSorting: false,
      meta: { label: "CLAVE DE ACCESO", exportKey: "clave_acceso", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap font-mono text-xs">{row.original.claveAcceso || TEXTO_VACIO}</span>,
    },
    {
      id: "numero_autorizacion",
      accessorFn: (row) => numeroAutorizacionSri(row) ?? "",
      header: "NÚMERO DE AUTORIZACIÓN",
      enableSorting: false,
      meta: { label: "NÚMERO DE AUTORIZACIÓN", exportKey: "numero_autorizacion", defaultHidden: true },
      cell: ({ row }) => <span className="whitespace-nowrap font-mono text-xs">{numeroAutorizacionSri(row.original) || TEXTO_VACIO}</span>,
    },
    {
      id: "acciones",
      header: "ACCIONES",
      enableSorting: false,
      meta: { label: "ACCIONES", hideable: false, exportable: false },
      cell: ({ row }) => {
        const fila = row.original;
        const borrador = fila.estado === "BORRADOR";
        const reenviable = fila.estado === "RECHAZADA" || fila.estado === "PENDIENTE_AUTORIZACION";
        const editable = borrador || fila.estado === "RECHAZADA";
        const cancelable = fila.estado !== "CANCELADA" && fila.estado !== "ENVIADA";
        const enviando = enviandoId === fila.id;
        return (
          <div onClick={(event) => event.stopPropagation()}>
            <RowActions
              actions={[
                { label: "Ver", icon: EyeIcon, onClick: () => acciones.onAbrir(fila) },
                { label: "PDF", icon: FileTextIcon, onClick: () => acciones.onDescargarPdf(fila) },
                ...(editable ? [{ label: "Editar", icon: PencilIcon, onClick: () => acciones.onEditar(fila) }] : []),
                ...(borrador || reenviable
                  ? [{ label: borrador ? "Enviar al SRI" : "Reenviar", icon: SendIcon, disabled: enviando, onClick: () => acciones.onEnviar(fila) }]
                  : []),
                ...(borrador ? [{ label: "Eliminar", icon: Trash2Icon, tone: "danger" as const, disabled: enviando, onClick: () => acciones.onEliminar(fila) }] : []),
                ...(cancelable ? [{ label: "Cancelar factura", icon: BanIcon, tone: "danger" as const, onClick: () => acciones.onCancelar(fila) }] : []),
              ]}
            />
          </div>
        );
      },
    },
  ];
}

/** Pestaña listado de facturas: filtros, filtro avanzado, orden, columnas, export, reporte PDF y pie de totales. */
export function FacturasTableSection({
  enviandoId,
  onNueva,
  onReporte,
  generandoReporte,
  onAbrir,
  onEditar,
  onEnviar,
  onEliminar,
  onCancelar,
  onDescargarPdf,
}: Readonly<FacturasTableSectionProps>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  /** Últimos parámetros con los que la tabla consultó: el reporte PDF usa los mismos filtros. */
  const ultimosParams = useRef<DataTableQueryParams>({ page: 1, size: 10 });
  const columnas = columnasFacturas(enviandoId, { onAbrir, onEditar, onEnviar, onEliminar, onCancelar, onDescargarPdf });
  const filtros = useMemo(() => crearFiltros(token), [token]);

  const obtenerFacturas = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<Factura>> => {
      ultimosParams.current = params;
      const lista = await listarFacturas(token, aFiltros(params));
      return {
        items: lista.data,
        total: lista.total,
        page: lista.page,
        size: lista.size,
        summary: { ...lista.totales },
      };
    },
    [token],
  );

  const toolbarActions: ReactNode = (
    <>
      <AppButton variant="outline" loading={generandoReporte} leftIcon={<FileTextIcon className="h-4 w-4" />} onClick={() => onReporte(ultimosParams.current)}>
        Reporte PDF
      </AppButton>
      <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={onNueva}>
        Nueva factura
      </AppButton>
    </>
  );

  return (
    <DataTable<Factura>
      tableId="facturacion-listado"
      columns={columnas}
      filters={filtros}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[FACTURACION_KEY, "listado"]}
      fetcher={obtenerFacturas}
      exportConfig={{ endpoint: FACTURAS_EXPORTAR_ENDPOINT }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar número, cliente o cédula/RUC"
      onRowClick={onAbrir}
      toolbarActions={toolbarActions}
      emptyTitle="Sin facturas"
      emptyDescription="No hay facturas que coincidan con la búsqueda o los filtros."
    />
  );
}

