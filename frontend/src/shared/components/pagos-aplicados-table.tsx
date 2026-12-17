"use client";

import Link from "next/link";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";

const TEXTO_VACIO = "—";

/**
 * Fila de PAGOS o COBROS APLICADOS. `pagoId` es el id del pago o del cobro: abre el registro en
 * `rutaBase?<parametro>=ID` cuando el backend lo informa.
 */
export interface PagoAplicadoFila {
  clave: string;
  numero: string;
  fecha: string | null;
  cuota: number | null;
  monto: number;
  estado: string;
  pagoId?: number | null;
  /** PAGO o NOTA_CREDITO. En NOTA_CREDITO, `pagoId` es el id de la nota y `numero` ya trae la referencia "N/C …". */
  tipo?: string | null;
}

/** Ruta del registro aplicado: /pagos (compras, CxP) o /cobros (CxC, facturas). */
export type RutaAplicado = "/pagos" | "/cobros";

interface PagosAplicadosTableProps {
  pagos: PagoAplicadoFila[];
  /** Módulo al que enlaza cada fila. Por defecto /pagos. */
  rutaBase?: RutaAplicado;
}

const PARAMETRO_POR_RUTA: Record<RutaAplicado, string> = { "/pagos": "pago", "/cobros": "cobro" };

/** Ruta de la nota de crédito de proveedor abierta en el drawer (?nc=ID). */
const RUTA_NOTA_CREDITO = "/notas-credito-proveedor";

/** Tabla PAGOS APLICADOS (o COBROS APLICADOS con rutaBase="/cobros") común a compras, CxP, CxC y facturas. */
export function PagosAplicadosTable({ pagos, rutaBase = "/pagos" }: Readonly<PagosAplicadosTableProps>) {
  if (pagos.length === 0) {
    return <p className="text-sm text-muted-foreground">{rutaBase === "/cobros" ? "Sin cobros aplicados." : "Sin pagos aplicados."}</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left">
            <th className="px-2 py-2 font-semibold">NÚMERO</th>
            <th className="px-2 py-2 font-semibold">FECHA</th>
            <th className="px-2 py-2 font-semibold"># CUOTA</th>
            <th className="px-2 py-2 text-right font-semibold">MONTO</th>
            <th className="px-2 py-2 font-semibold">ESTADO</th>
          </tr>
        </thead>
        <tbody>
          {pagos.map((pago) => (
            <tr key={pago.clave} className="border-b border-border/60">
              <td className="px-2 py-2 whitespace-nowrap">
                {pago.tipo === "NOTA_CREDITO" && pago.pagoId ? (
                  <Link href={`${RUTA_NOTA_CREDITO}?nc=${pago.pagoId}`} className="font-medium text-primary underline-offset-4 hover:underline">
                    {pago.numero || TEXTO_VACIO}
                  </Link>
                ) : pago.pagoId ? (
                  <Link href={`${rutaBase}?${PARAMETRO_POR_RUTA[rutaBase]}=${pago.pagoId}`} className="font-medium text-primary underline-offset-4 hover:underline">
                    {pago.numero}
                  </Link>
                ) : (
                  pago.numero || TEXTO_VACIO
                )}
              </td>
              <td className="px-2 py-2 whitespace-nowrap">{pago.fecha ? formatearFecha(pago.fecha) : TEXTO_VACIO}</td>
              <td className="px-2 py-2 tabular-nums">{pago.cuota ?? TEXTO_VACIO}</td>
              <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(pago.monto)}</td>
              <td className="px-2 py-2 whitespace-nowrap">{pago.estado}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
