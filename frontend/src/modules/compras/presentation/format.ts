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
