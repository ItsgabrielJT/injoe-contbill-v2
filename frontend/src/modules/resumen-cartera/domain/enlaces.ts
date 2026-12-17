/* Enlaces de los comprobantes del estado de cuenta. Funciones puras. */

/** Ruta del comprobante según su tipo y parámetro de consulta. Sin id o tipo desconocido: null (solo texto). */
const RUTAS_COMPROBANTE: Record<string, (id: number) => string> = {
  COMPRA: (id) => `/compras?compra=${id}`,
  RETENCION: (id) => `/compras?compra=${id}`,
  NOTA_VENTA_COMPRA: (id) => `/notas-venta-compra?nota=${id}`,
  FACTURA: (id) => `/facturacion?factura=${id}`,
  PAGO: (id) => `/pagos?pago=${id}`,
  COBRO: (id) => `/cobros?cobro=${id}`,
  NOTA_CREDITO_PROVEEDOR: (id) => `/notas-credito-proveedor?nc=${id}`,
};

export function enlaceComprobante(tipo: string | null, id: number | null): string | null {
  if (tipo === null || id === null) return null;
  const ruta = RUTAS_COMPROBANTE[tipo];
  return ruta ? ruta(id) : null;
}
