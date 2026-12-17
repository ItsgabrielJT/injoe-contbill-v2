/* Reparto compartido de pagos y cobros. Funciones puras, aritmética en centavos. */

export interface CuotaParaReparto {
  id: number;
  fechaVencimiento: string;
  numeroCuota: number;
  saldo: number;
}

export interface AplicacionReparto {
  cuotaId: number;
  monto: number;
}

function aCentavos(valor: number): number {
  return Math.round(valor * 100);
}

/** Suma de saldos de las cuotas (dinero en número, redondeado a centavos). */
export function sumaSaldos(cuotas: readonly CuotaParaReparto[]): number {
  return cuotas.reduce((suma, cuota) => suma + aCentavos(cuota.saldo), 0) / 100;
}

/**
 * Reparte el total en orden de vencimiento (fecha, luego número de cuota, luego id).
 * Cada cuota recibe hasta su saldo; la última que se toca recibe el resto. Solo salen cuotas con monto > 0.
 */
export function repartirPorVencimiento(cuotas: readonly CuotaParaReparto[], total: number): AplicacionReparto[] {
  const ordenadas = [...cuotas].sort(
    (a, b) =>
      a.fechaVencimiento.localeCompare(b.fechaVencimiento) || a.numeroCuota - b.numeroCuota || a.id - b.id,
  );
  let restante = aCentavos(total);
  const aplicaciones: AplicacionReparto[] = [];
  for (const cuota of ordenadas) {
    if (restante <= 0) break;
    const aplicado = Math.min(aCentavos(cuota.saldo), restante);
    if (aplicado <= 0) continue;
    aplicaciones.push({ cuotaId: cuota.id, monto: aplicado / 100 });
    restante -= aplicado;
  }
  return aplicaciones;
}
