/* Cálculos de compras en vivo (vista previa de UI). Port de las fórmulas de disar (facturación, SPEC-007) sin propina.
 * El backend es la autoridad: esto solo muestra totales antes de guardar. Funciones puras. */
import type { TipoImpuesto } from "./entities";

/** Redondeo half-up a `decimales`, con corrección de ruido de coma flotante. */
export function redondearDecimales(valor: number, decimales: number): number {
  if (!Number.isFinite(valor)) return valor;
  const factor = Math.pow(10, decimales);
  const escalado = Number((Math.abs(valor) * factor).toPrecision(15));
  const redondeado = Math.floor(escalado + 0.5) / factor;
  return valor < 0 ? -redondeado : redondeado;
}

/** Centavos (2 decimales, half-up). */
export function redondearDinero(valor: number): number {
  return redondearDecimales(valor, 2);
}

/** Porcentaje de IVA de cada tipo de impuesto. */
export function porcentajeImpuesto(tipo: TipoImpuesto): number {
  if (tipo === "15") return 15;
  if (tipo === "5") return 5;
  return 0;
}

/** Línea con valores numéricos (ya convertidos desde el formulario). */
export interface EntradaLineaCompra {
  cantidad: number;
  precioUnitario: number;
  descuentoPorcentaje: number;
  tipoImpuesto: TipoImpuesto;
}

export interface TotalesLinea {
  bruto: number;
  descuento: number;
  subtotal: number;
  iva: number;
  ice: number;
  total: number;
}

/** Totales de una línea: bruto = cantidad × precio; subtotal = bruto − descuento; IVA = subtotal × tarifa. */
export function calcularLinea(linea: EntradaLineaCompra): TotalesLinea {
  const bruto = redondearDinero(linea.cantidad * linea.precioUnitario);
  const descuento = redondearDinero((bruto * linea.descuentoPorcentaje) / 100);
  const subtotal = redondearDinero(bruto - descuento);
  const iva = redondearDinero((subtotal * porcentajeImpuesto(linea.tipoImpuesto)) / 100);
  const ice = 0;
  const total = redondearDinero(subtotal + iva + ice);
  return { bruto, descuento, subtotal, iva, ice, total };
}

export interface TotalesCompraCalculados {
  subtotal15: number;
  subtotal5: number;
  subtotal0: number;
  subtotalObjeto: number;
  subtotalExento: number;
  descuento: number;
  iva15: number;
  iva5: number;
  ice: number;
  /** Subtotal sin impuestos: base de la retención RENTA. */
  subtotalSinImpuestos: number;
  /** IVA total: base de la retención IVA. */
  ivaTotal: number;
  total: number;
}

/** Totales de la compra a partir de sus líneas (sin propina). */
export function calcularTotalesCompra(lineas: readonly EntradaLineaCompra[]): TotalesCompraCalculados {
  const totales = lineas.map(calcularLinea);
  const sumaPor = (tipo: TipoImpuesto, campo: "subtotal" | "iva"): number =>
    redondearDinero(
      lineas.reduce((suma, linea, indice) => (linea.tipoImpuesto === tipo ? suma + totales[indice][campo] : suma), 0),
    );

  const subtotal15 = sumaPor("15", "subtotal");
  const subtotal5 = sumaPor("5", "subtotal");
  const subtotal0 = sumaPor("0", "subtotal");
  const subtotalObjeto = sumaPor("no_objeto", "subtotal");
  const subtotalExento = sumaPor("exento_iva", "subtotal");
  const iva15 = sumaPor("15", "iva");
  const iva5 = sumaPor("5", "iva");
  const descuento = redondearDinero(totales.reduce((suma, linea) => suma + linea.descuento, 0));
  const subtotalSinImpuestos = redondearDinero(subtotal15 + subtotal5 + subtotal0 + subtotalObjeto + subtotalExento);
  const ivaTotal = redondearDinero(iva15 + iva5);
  const total = redondearDinero(subtotalSinImpuestos + ivaTotal);

  return {
    subtotal15,
    subtotal5,
    subtotal0,
    subtotalObjeto,
    subtotalExento,
    descuento,
    iva15,
    iva5,
    ice: 0,
    subtotalSinImpuestos,
    ivaTotal,
    total,
  };
}
