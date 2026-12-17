import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";

const SI_NO = [
  { value: "SI", label: "SÍ" },
  { value: "NO", label: "NO" },
];

/** Campos comunes de todo catálogo: estado y auditoría. Los nombres coinciden con la lista blanca del backend. */
export const CAMPOS_COMUNES_FILTRO: AdvancedFilterField[] = [
  { key: "activo", label: "ESTADO", type: "enum", options: [{ value: "SI", label: "ACTIVO" }, { value: "NO", label: "INACTIVO" }] },
  { key: "creado_en", label: "CREADO EN", type: "date" },
  { key: "creado_por_nombre", label: "CREADO POR", type: "text" },
  { key: "actualizado_en", label: "ACTUALIZADO EN", type: "date" },
  { key: "actualizado_por_nombre", label: "ACTUALIZADO POR", type: "text" },
  { key: "eliminado_en", label: "ELIMINADO EN", type: "date" },
  { key: "eliminado_por_nombre", label: "ELIMINADO POR", type: "text" },
];

/** Campos propios del catálogo seguidos de los comunes. */
export function camposFiltro(propios: AdvancedFilterField[]): AdvancedFilterField[] {
  return [...propios, ...CAMPOS_COMUNES_FILTRO];
}

export { SI_NO };
