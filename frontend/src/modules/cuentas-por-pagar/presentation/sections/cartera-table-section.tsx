"use client";

import { useCallback } from "react";
import {
  DataTable,
  type AsyncSelectFilterDef,
  type DataTableColumn,
  type DataTableQueryParams,
  type FilterDef,
  type PageResult,
} from "@/shared/components/data-table";
import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type {
  CarteraCxp,
  ConsultaCarteraCxp,
  CuotaCxp,
  DocumentoRefCxp,
  EstadoCxp,
  ProveedorCxp,
  TipoDocumentoCxp,
} from "../../domain/entities";
import {
  CARTERA_OPCIONES,
  ESTADO_OPCIONES,
  TIPO_DOCUMENTO_OPCIONES,
  carteraInfo,
  estadoInfo,
} from "../../domain/status";
import { CXP_KEY } from "../../domain/query-keys";
import { CXP_EXPORTAR_ENDPOINT, cuentasPorPagarApi } from "../../infrastructure/cuentas-por-pagar-api";

const TEXTO_VACIO = "—";

const proveedorFilter: AsyncSelectFilterDef<ProveedorCxp> = {
  type: "async-select",
  key: "proveedor_id",
  label: "Proveedor",
  fetcher: (search) => cuentasPorPagarApi.buscarProveedores(search),
  getValue: (proveedor) => proveedor.id,
  getLabel: (proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`,
  queryKey: [CXP_KEY, "filtro-proveedores"],
  placeholder: "Buscar proveedor (3+ caracteres)…",
};

const FILTROS: FilterDef[] = [
  { type: "select", key: "estado", label: "Estado", options: ESTADO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { type: "select", key: "cartera", label: "Cartera", options: CARTERA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { type: "select", key: "tipo_documento", label: "Tipo de documento", options: TIPO_DOCUMENTO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  proveedorFilter,
  { type: "date", key: "emision_desde", label: "Emisión desde" },
  { type: "date", key: "emision_hasta", label: "Emisión hasta" },
  { type: "date", key: "vence_desde", label: "Vence desde" },
  { type: "date", key: "vence_hasta", label: "Vence hasta" },
  { type: "boolean", key: "solo_vencidas", label: "Solo vencidas", trueLabel: "SÍ", falseLabel: "NO" },
];

/** Campos del filtro avanzado: claves = lista blanca del backend (cuentas_por_pagar). */
const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "nombre", label: "Nombre", type: "text" },
  { key: "identificacion", label: "Identificación", type: "text" },
  { key: "numero_documento", label: "Número", type: "text" },
  { key: "tipo_documento", label: "Tipo dcto.", type: "enum", options: TIPO_DOCUMENTO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "estado", label: "Estado", type: "enum", options: ESTADO_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "cartera", label: "Cartera", type: "enum", options: CARTERA_OPCIONES.map((o) => ({ value: o.value, label: o.label })) },
  { key: "numero_cuota", label: "# cuota", type: "number" },
  { key: "fecha_emision", label: "Fecha emisión", type: "date" },
  { key: "fecha_vencimiento", label: "Fecha vence", type: "date" },
  { key: "dias", label: "Días", type: "number" },
  { key: "monto", label: "$ cuota", type: "number" },
  { key: "pagado", label: "$ pagado", type: "number" },
  { key: "saldo", label: "$ saldo", type: "number" },
  { key: "pendiente", label: "$ pendiente", type: "number" },
  { key: "total_documento", label: "Total docto", type: "number" },
  { key: "proveedor_id", label: "Cód.", type: "number" },
];

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}

function textoFecha(valor: string | null | undefined): string {
  return formatearFecha(valor) || TEXTO_VACIO;
}

function parseTexto(valor: string | number | undefined): string | undefined {
  return typeof valor === "string" && valor !== "" ? valor : undefined;
}

function parseEntero(valor: string | number | undefined): number | undefined {
  if (typeof valor !== "string" || valor === "") return undefined;
  const numero = Number(valor);
  return Number.isInteger(numero) && numero > 0 ? numero : undefined;
}

function parseOpcion<T extends string>(valor: string | number | undefined, opciones: readonly { value: T }[]): T | undefined {
  return opciones.find((opcion) => opcion.value === valor)?.value;
}

/** Convierte los parámetros de la tabla (URL) en la consulta tipada del API. */
function aConsulta(params: DataTableQueryParams): ConsultaCarteraCxp {
  return {
    page: params.page,
    size: params.size,
    search: params.search,
    sort: params.sort,
    filters: parseTexto(params.filters),
    proveedorId: parseEntero(params.proveedor_id),
    tipoDocumento: parseOpcion<TipoDocumentoCxp>(params.tipo_documento, TIPO_DOCUMENTO_OPCIONES),
    cartera: parseOpcion<CarteraCxp>(params.cartera, CARTERA_OPCIONES),
    estado: parseOpcion<EstadoCxp>(params.estado, ESTADO_OPCIONES),
    emisionDesde: parseTexto(params.emision_desde),
    emisionHasta: parseTexto(params.emision_hasta),
    venceDesde: parseTexto(params.vence_desde),
    venceHasta: parseTexto(params.vence_hasta),
    soloVencidas: params.solo_vencidas === "true" ? true : undefined,
  };
}

/** Monto de pie: lee el total del conjunto filtrado (no de la página). */
function pieMonto(valor: number | undefined) {
  return <span className="block text-right font-semibold tabular-nums whitespace-nowrap">{formatearDinero(valor ?? 0)}</span>;
}

function celdaMonto(valor: number | null) {
  const texto = valor === null ? TEXTO_VACIO : formatearDinero(valor);
  return <span className="block text-right tabular-nums whitespace-nowrap">{texto}</span>;
}

function celdaTexto(valor: string | null | undefined) {
  return <span className="whitespace-nowrap">{textoOpcional(valor)}</span>;
}

interface CarteraTableSectionProps {
  onAbrirDocumento: (ref: DocumentoRefCxp) => void;
}

/** Columnas de CARTERA en el orden de la spec. Sin ACCIONES: el detalle se abre con la fila o con NÚMERO. */
function columnasCartera(onAbrirDocumento: (ref: DocumentoRefCxp) => void): DataTableColumn<CuotaCxp>[] {
  return [
    {
      id: "nombre",
      accessorFn: (row) => row.nombre,
      header: "NOMBRE",
      meta: {
        label: "Nombre",
        exportKey: "nombre",
        hideable: false,
        footer: () => <span className="font-semibold whitespace-nowrap">Totales</span>,
      },
      cell: ({ row }) => <span className="whitespace-nowrap uppercase">{row.original.nombre}</span>,
    },
    {
      id: "telefono",
      accessorFn: (row) => row.telefono ?? "",
      header: "TELÉFONO",
      enableSorting: false,
      meta: { label: "TELÉFONO", exportKey: "telefono" },
      cell: ({ row }) => celdaTexto(row.original.telefono),
    },
    {
      id: "correo",
      accessorFn: (row) => row.correo ?? "",
      header: "E-MAIL",
      enableSorting: false,
      meta: { label: "E-MAIL", exportKey: "correo" },
      cell: ({ row }) => celdaTexto(row.original.correo),
    },
    {
      id: "tipo_identificacion",
      accessorFn: (row) => row.tipoIdentificacion,
      header: "TIPO ID.",
      enableSorting: false,
      meta: { label: "TIPO ID.", exportKey: "tipo_identificacion" },
      cell: ({ row }) => celdaTexto(row.original.tipoIdentificacion),
    },
    {
      id: "identificacion",
      accessorFn: (row) => row.identificacion,
      header: "IDENTIFICACIÓN",
      meta: { label: "IDENTIFICACIÓN", exportKey: "identificacion" },
      cell: ({ row }) => celdaTexto(row.original.identificacion),
    },
    {
      id: "tipo_documento",
      accessorFn: (row) => row.tipoDocumento,
      header: "TIPO DCTO.",
      meta: { label: "TIPO DCTO.", exportKey: "tipo_documento" },
      cell: ({ row }) => celdaTexto(row.original.tipoDocumento),
    },
    {
      id: "numero_documento",
      accessorFn: (row) => row.numeroDocumento ?? "",
      header: "NÚMERO",
      meta: { label: "NÚMERO", exportKey: "numero_documento", hideable: false },
      cell: ({ row }) => (
        <button
          type="button"
          className="doc-link whitespace-nowrap"
          onClick={(event) => {
            event.stopPropagation();
            onAbrirDocumento({ tipo: row.original.tipoDocumento, id: row.original.documentoId });
          }}
        >
          {textoOpcional(row.original.numeroDocumento)}
        </button>
      ),
    },
    {
      id: "fecha_emision",
      accessorFn: (row) => row.fechaEmision,
      header: "FECHA EMISIÓN",
      meta: { label: "FECHA EMISIÓN", exportKey: "fecha_emision" },
      cell: ({ row }) => <span className="whitespace-nowrap">{textoFecha(row.original.fechaEmision)}</span>,
    },
    {
      id: "numero_cuota",
      accessorFn: (row) => row.numeroCuota,
      header: "# CUOTA",
      meta: { label: "# CUOTA", exportKey: "numero_cuota" },
      cell: ({ row }) => <span className="tabular-nums">{row.original.numeroCuota}</span>,
    },
    {
      id: "fecha_vencimiento",
      accessorFn: (row) => row.fechaVencimiento,
      header: "FECHA VENCE",
      meta: { label: "FECHA VENCE", exportKey: "fecha_vencimiento" },
      cell: ({ row }) => <span className="whitespace-nowrap">{textoFecha(row.original.fechaVencimiento)}</span>,
    },
    {
      id: "dias",
      accessorFn: (row) => row.dias ?? -1,
      header: "DÍAS",
      meta: { label: "DÍAS", exportKey: "dias" },
      cell: ({ row }) => <span className="tabular-nums">{row.original.dias ?? TEXTO_VACIO}</span>,
    },
    {
      id: "cartera",
      accessorFn: (row) => row.cartera,
      header: "CARTERA",
      meta: { label: "CARTERA", exportKey: "cartera" },
      cell: ({ row }) => {
        const info = carteraInfo(row.original.cartera);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
      },
    },
    {
      id: "monto",
      accessorFn: (row) => row.monto,
      header: "$ CUOTA",
      meta: {
        label: "$ cuota",
        exportKey: "monto",
        footer: (summary) => pieMonto(summary?.cuota),
      },
      cell: ({ row }) => celdaMonto(row.original.monto),
    },
    {
      id: "pagado",
      accessorFn: (row) => row.pagado,
      header: "$ PAGADO",
      meta: {
        label: "$ pagado",
        exportKey: "pagado",
        footer: (summary) => pieMonto(summary?.pagado),
      },
      cell: ({ row }) => celdaMonto(row.original.pagado),
    },
    {
      id: "retencion",
      accessorFn: (row) => row.retencion,
      header: "$ RETENCIÓN",
      enableSorting: false,
      meta: {
        label: "$ retención",
        exportKey: "retencion",
        footer: (summary) => pieMonto(summary?.retencion),
      },
      cell: ({ row }) => celdaMonto(row.original.retencion),
    },
    {
      id: "saldo",
      accessorFn: (row) => row.saldo,
      header: "$ SALDO",
      meta: {
        label: "$ saldo",
        exportKey: "saldo",
        footer: (summary) => pieMonto(summary?.saldo),
      },
      cell: ({ row }) => celdaMonto(row.original.saldo),
    },
    {
      id: "pendiente",
      accessorFn: (row) => row.pendiente,
      header: "$ PENDIENTE",
      meta: {
        label: "$ pendiente",
        exportKey: "pendiente",
        footer: (summary) => pieMonto(summary?.pendiente),
      },
      cell: ({ row }) => celdaMonto(row.original.pendiente),
    },
    {
      id: "proveedor_id",
      accessorFn: (row) => row.proveedorId,
      header: "CÓD.",
      meta: { label: "CÓD.", exportKey: "proveedor_id" },
      cell: ({ row }) => <span className="tabular-nums">{row.original.proveedorId}</span>,
    },
    {
      id: "total_documento",
      accessorFn: (row) => row.totalDocumento ?? 0,
      header: "TOTAL DOCTO",
      meta: { label: "TOTAL DOCTO", exportKey: "total_documento" },
      cell: ({ row }) => celdaMonto(row.original.totalDocumento),
    },
    {
      id: "estado",
      accessorFn: (row) => row.estado,
      header: "ESTADO",
      meta: { label: "ESTADO", exportKey: "estado" },
      cell: ({ row }) => {
        const info = estadoInfo(row.original.estado);
        return <DocumentStatusChip tone={info.tone} label={info.label} />;
      },
    },
  ];
}

/** Pestaña CARTERA: listado por cuota con filtros rápidos, avanzado, orden, columnas, export y pie de totales. */
export function CarteraTableSection({ onAbrirDocumento }: Readonly<CarteraTableSectionProps>) {
  const columnas = columnasCartera(onAbrirDocumento);
  const abrirDesdeFila = useCallback(
    (fila: CuotaCxp) => onAbrirDocumento({ tipo: fila.tipoDocumento, id: fila.documentoId }),
    [onAbrirDocumento],
  );

  const obtenerCartera = useCallback(
    async (params: DataTableQueryParams): Promise<PageResult<CuotaCxp>> => {
      const listado = await cuentasPorPagarApi.listarCartera(aConsulta(params));
      return {
        items: listado.items,
        total: listado.total,
        page: listado.page,
        size: listado.size,
        summary: {
          cuota: listado.totales.cuota,
          pagado: listado.totales.pagado,
          retencion: listado.totales.retencion,
          saldo: listado.totales.saldo,
          pendiente: listado.totales.pendiente,
        },
      };
    },
    [],
  );

  return (
    <DataTable<CuotaCxp>
      tableId="cuentas-por-pagar-cartera"
      columns={columnas}
      filters={FILTROS}
      advancedFilter={{ fields: CAMPOS_AVANZADOS }}
      queryKey={[CXP_KEY, "cartera"]}
      fetcher={obtenerCartera}
      exportConfig={{ endpoint: CXP_EXPORTAR_ENDPOINT, formatParam: "formato" }}
      getRowId={(row) => String(row.id)}
      uppercaseSearch
      searchPlaceholder="Buscar por nombre, identificación o número"
      onRowClick={abrirDesdeFila}
      emptyTitle="Sin cuentas por pagar"
      emptyDescription="No hay cuotas que coincidan con la búsqueda o los filtros."
    />
  );
}
