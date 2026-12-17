import type { ComprobanteItem, ProductoNuevoInput, TipoImpuesto } from "../../domain/entities";
import { tipoImpuestoSugerido } from "../../domain/labels";

/** Valores del formulario de producto nuevo (homologación de un ítem). */
export interface ProductoNuevoValores {
  codigo: string;
  nombre: string;
  descripcion: string;
  codigoBarras: string;
  categoriaId: number | null;
  unidadMedida: string;
  precioVenta: string;
  tipoImpuesto: TipoImpuesto | null;
  aplicaIva: boolean;
  activo: boolean;
}

/** Valores prellenados desde el ítem del XML: código, nombre, IVA y unidad por defecto. */
export function valoresProductoDesdeItem(item: ComprobanteItem): ProductoNuevoValores {
  const codigo = item.codigoPrincipal ?? (item.numeroLinea !== null ? String(item.numeroLinea) : "");
  return {
    codigo: codigo.toUpperCase(),
    nombre: item.descripcion.toUpperCase(),
    descripcion: "",
    codigoBarras: "",
    categoriaId: null,
    unidadMedida: "UN",
    precioVenta: item.precioUnitario.toFixed(2),
    tipoImpuesto: tipoImpuestoSugerido(item.codigoPorcentaje, item.tarifaIva),
    aplicaIva: item.tarifaIva > 0,
    activo: true,
  };
}

/** Primer error de validación del producto nuevo (null si el formulario es válido). */
export function errorProductoNuevo(valores: ProductoNuevoValores): string | null {
  if (valores.codigo.trim() === "") return "El código es obligatorio";
  if (valores.codigo.trim().length > 20) return "El código admite máximo 20 caracteres";
  if (valores.nombre.trim() === "") return "El nombre es obligatorio";
  if (valores.categoriaId === null) return "La categoría es obligatoria";
  if (valores.unidadMedida.trim() === "") return "La unidad de medida es obligatoria";
  if (valores.tipoImpuesto === null) return "Selecciona el tipo de IVA";
  const precio = Number(valores.precioVenta);
  if (valores.precioVenta.trim() === "" || !Number.isFinite(precio) || precio < 0) {
    return "El precio de venta no es válido";
  }
  return null;
}

/** Del formulario al payload de producto nuevo. Requiere valores válidos (ver errorProductoNuevo). */
export function aProductoNuevoInput(valores: ProductoNuevoValores): ProductoNuevoInput {
  return {
    codigo: valores.codigo.trim(),
    nombre: valores.nombre.trim(),
    descripcion: valores.descripcion.trim() || null,
    codigoBarras: valores.codigoBarras.trim() || null,
    categoriaId: valores.categoriaId ?? 0,
    unidadMedida: valores.unidadMedida.trim(),
    precioVenta: Number(valores.precioVenta),
    tipoImpuesto: valores.tipoImpuesto ?? "0",
    aplicaIva: valores.aplicaIva,
    activo: valores.activo,
  };
}
