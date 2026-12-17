import type { ReactNode } from "react";
import type { DataTableColumn } from "@/shared/components/data-table";
import { StatusBadge } from "@/shared/components/status-badge";
import type { RegistroCatalogo } from "@/modules/catalogos/domain/entities";
import { aMayusculas, formatearFechaHora } from "@/shared/lib/formato";

type ValorColumna = string | number | null;

/**
 * Columna de catálogo. `id` es el nombre del campo en el backend (orden y filtro).
 * `valor` alimenta el orden de la tabla; `celda` (opcional) es lo que se pinta.
 */
export function columnaCatalogo<T extends object>(
  id: string,
  etiqueta: string,
  valor: (registro: T) => ValorColumna,
  celda?: (registro: T) => ReactNode,
): DataTableColumn<T> {
  return {
    id,
    header: etiqueta,
    accessorFn: (registro: T) => valor(registro),
    cell: ({ row }) => (celda ? celda(row.original) : (valor(row.original) ?? "")),
    meta: { label: etiqueta, exportable: false },
  };
}

/** Columna ESTADO (activo o inactivo). Su id `activo` coincide con el campo del backend. */
export function columnaEstado<T extends RegistroCatalogo>(): DataTableColumn<T> {
  return columnaCatalogo<T>(
    "activo",
    "ESTADO",
    (registro) => (registro.activo ? "SI" : "NO"),
    (registro) => <StatusBadge active={registro.activo} />,
  );
}

export function textoSiNo(valor: boolean): string {
  return valor ? "SÍ" : "NO";
}

/** Columnas de AUDITORÍA (incluye eliminados). Los ids son los campos de orden del backend. */
export function columnasAuditoria<T extends RegistroCatalogo>(
  etiquetaRegistro: string,
  nombreRegistro: (registro: T) => string,
): DataTableColumn<T>[] {
  const texto = (valor: string | null) => aMayusculas(valor) ?? "";
  return [
    { ...columnaCatalogo<T>("nombre_registro", etiquetaRegistro, (registro) => nombreRegistro(registro), (registro) => nombreRegistro(registro)), enableSorting: false },
    columnaCatalogo<T>("creado_por_nombre", "CREADO POR", (registro) => registro.creadoPor ?? "", (registro) => texto(registro.creadoPor)),
    columnaCatalogo<T>("creado_en", "CREADO EN", (registro) => registro.creadoEn ?? "", (registro) => formatearFechaHora(registro.creadoEn)),
    columnaCatalogo<T>("actualizado_por_nombre", "ACTUALIZADO POR", (registro) => registro.actualizadoPor ?? "", (registro) => texto(registro.actualizadoPor)),
    columnaCatalogo<T>("actualizado_en", "ACTUALIZADO EN", (registro) => registro.actualizadoEn ?? "", (registro) => formatearFechaHora(registro.actualizadoEn)),
    columnaCatalogo<T>("eliminado_por_nombre", "ELIMINADO POR", (registro) => registro.eliminadoPor ?? "", (registro) => texto(registro.eliminadoPor)),
    columnaCatalogo<T>("eliminado_en", "ELIMINADO EN", (registro) => registro.eliminadoEn ?? "", (registro) => formatearFechaHora(registro.eliminadoEn)),
    columnaEstado<T>(),
  ];
}
