import type { AdvancedFilterField } from "@/shared/components/data-table/advanced-filter/types";

const SI_NO = [
  { value: "SI", label: "Sí" },
  { value: "NO", label: "No" },
];

/** Campos comunes de todo catálogo: estado y auditoría. Los nombres coinciden con la lista blanca del backend. */
export const CAMPOS_COMUNES_FILTRO: AdvancedFilterField[] = [
  { key: "activo", label: "Estado", type: "enum", options: [{ value: "SI", label: "Activo" }, { value: "NO", label: "Inactivo" }] },
  { key: "creado_en", label: "Creado en", type: "date" },
  { key: "creado_por_nombre", label: "Creado por", type: "text" },
  { key: "actualizado_en", label: "Actualizado en", type: "date" },
  { key: "actualizado_por_nombre", label: "Actualizado por", type: "text" },
  { key: "eliminado_en", label: "Eliminado en", type: "date" },
  { key: "eliminado_por_nombre", label: "Eliminado por", type: "text" },
];

/** Campos propios del catálogo seguidos de los comunes. */
export function camposFiltro(propios: AdvancedFilterField[]): AdvancedFilterField[] {
  return [...propios, ...CAMPOS_COMUNES_FILTRO];
}

export { SI_NO };
