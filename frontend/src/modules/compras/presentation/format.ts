/* Formatos de monto de la UI de compras (mismo formato que facturación de disar). */
const FORMATO_MONTO = new Intl.NumberFormat("es-EC", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Monto con símbolo: "$ 1.234,56". */
export function formatMoneyCompra(valor: number | null | undefined): string {
  return `$ ${FORMATO_MONTO.format(valor ?? 0)}`;
}

/** Monto sin símbolo (columnas de tabla): "1.234,56". */
export function formatAmountCompra(valor: number | null | undefined): string {
  return FORMATO_MONTO.format(valor ?? 0);
}

const FORMATO_CANTIDAD = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 6 });

/** Cantidad de ítem con 2 a 6 decimales: "10.264" o "2.00" (en-US, como el resto del drawer). */
export function formatearCantidad(valor: number | null | undefined): string {
  return FORMATO_CANTIDAD.format(valor ?? 0);
}

/** Precio unitario con símbolo y 2 a 6 decimales: "$ 2.372174". */
export function formatearPrecioUnitario(valor: number | null | undefined): string {
  return `$ ${FORMATO_CANTIDAD.format(valor ?? 0)}`;
}
