"use client";

import { CalculatorIcon } from "lucide-react";
import { SectionCard } from "@/shared/components/section-card";
import { formatearFecha } from "@/shared/lib/formato";
import type { CuotaPrevista } from "../../domain/entities";
import type { TotalesCompraCalculados } from "../../domain/calculations";
import { formatMoneyCompra } from "../format";

export interface CompraSummaryProps {
  /** Totales calculados en vivo a partir de las líneas. */
  totales: TotalesCompraCalculados;
  /** Suma de las retenciones aplicadas. */
  totalRetenido: number;
  /** Cronograma de cuotas previsto por la vista previa del backend. */
  cronograma: CuotaPrevista[];
}

function FilaResumen({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: string }>) {
  return (
    <div className="flex items-center justify-between gap-4 text-sm">
      <dt className="text-muted-foreground">{etiqueta}</dt>
      <dd className="tabular-nums">{valor}</dd>
    </div>
  );
}

/** Resumen financiero (como disar): subtotales, descuento e IVA; caja TOTAL A PAGAR. Debajo, retención, neto y cronograma. */
export function CompraSummary({ totales, totalRetenido, cronograma }: Readonly<CompraSummaryProps>) {
  const exentoONoObjeto = totales.subtotalObjeto + totales.subtotalExento;
  const impuestos = totales.iva15 + totales.iva5 + totales.ice;

  return (
    <SectionCard dense title="Resumen financiero" icon={CalculatorIcon}>
      <div className="grid gap-4 md:grid-cols-2">
        <dl className="flex flex-col gap-2">
          <FilaResumen etiqueta="Subtotal gravado 15%" valor={formatMoneyCompra(totales.subtotal15)} />
          <FilaResumen etiqueta="Subtotal gravado 5%" valor={formatMoneyCompra(totales.subtotal5)} />
          <FilaResumen etiqueta="Exento / No objeto de IVA" valor={formatMoneyCompra(exentoONoObjeto)} />
          <FilaResumen etiqueta="Subtotal 0%" valor={formatMoneyCompra(totales.subtotal0)} />
          <FilaResumen etiqueta="Descuento" valor={formatMoneyCompra(totales.descuento)} />
          <FilaResumen etiqueta="Impuestos (IVA)" valor={formatMoneyCompra(impuestos)} />
        </dl>

        <div className="flex items-center justify-between gap-3 self-end rounded-xl bg-brand-petroleum/10 p-4">
          <span className="text-sm font-semibold tracking-wider text-brand-ink uppercase">Total a pagar</span>
          <span className="font-heading text-xl font-semibold tabular-nums text-brand-ink">{formatMoneyCompra(totales.total)}</span>
        </div>
      </div>

      <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
        <FilaResumen etiqueta="Retención" valor={formatMoneyCompra(totalRetenido)} />
        <FilaResumen etiqueta="Neto a pagar" valor={formatMoneyCompra(totales.total - totalRetenido)} />
      </dl>

      {cronograma.length > 0 ? (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-2 py-2 font-semibold"># CUOTA</th>
                <th className="px-2 py-2 font-semibold">VENCE</th>
                <th className="px-2 py-2 text-right font-semibold">MONTO</th>
                <th className="px-2 py-2 text-right font-semibold">RETENCIÓN</th>
                <th className="px-2 py-2 text-right font-semibold">SALDO</th>
              </tr>
            </thead>
            <tbody>
              {cronograma.map((cuota) => (
                <tr key={cuota.numeroCuota} className="border-b border-border/60">
                  <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                  <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatMoneyCompra(cuota.monto)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatMoneyCompra(cuota.retencion)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatMoneyCompra(cuota.saldo)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </SectionCard>
  );
}
