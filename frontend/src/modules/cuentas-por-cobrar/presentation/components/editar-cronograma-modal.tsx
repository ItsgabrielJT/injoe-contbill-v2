"use client";

import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { MoneyInput } from "@/shared/components/money-input";
import { formatearDinero, formatearNumero } from "@/shared/lib/formato";
import type { CambioCronogramaCxc, CuotaCxc, DocumentoCxc, DocumentoRefCxc } from "../../domain/entities";
import { estadoInfo } from "../../domain/status";
import { mensajeErrorCxc, useEditarCuotaCxc } from "../hooks/use-cuentas-por-cobrar";

const PATRON_MONTO = /^\d+(\.\d{1,2})?$/;

/** Una cuota está bloqueada si está pagada o anulada: no admite cambios de monto ni fecha. */
function cuotaBloqueada(cuota: CuotaCxc): boolean {
  return cuota.estadoCuota === "PAGADA" || cuota.estadoCuota === "ANULADA";
}

interface EditarCronogramaModalProps {
  abierto: boolean;
  onCerrar: () => void;
  referencia: DocumentoRefCxc;
  documento: DocumentoCxc;
}

interface Borrador {
  monto: string;
  fecha: string;
}

/**
 * Edita el cronograma del documento. Conserva el número de cuotas y el total del documento;
 * las cuotas pagadas o anuladas quedan bloqueadas. Cada cuota cambiada se guarda en cascada en el backend.
 */
export function EditarCronogramaModal({ abierto, onCerrar, referencia, documento }: Readonly<EditarCronogramaModalProps>) {
  const [borradores, setBorradores] = useState<Record<number, Borrador>>(() =>
    Object.fromEntries(documento.cuotas.map((cuota) => [cuota.id, { monto: String(cuota.monto), fecha: cuota.fechaVencimiento }])),
  );
  const [error, setError] = useState<string | null>(null);
  const editar = useEditarCuotaCxc(referencia);

  const sumaCronograma = documento.cuotas.reduce((suma, cuota) => {
    const monto = borradores[cuota.id]?.monto ?? String(cuota.monto);
    return suma + (PATRON_MONTO.test(monto) ? Number(monto) : 0);
  }, 0);
  const cuadra = Math.abs(sumaCronograma - documento.cabecera.total) < 0.005;

  function actualizar(cuotaId: number, campo: keyof Borrador, valor: string) {
    setBorradores((actual) => ({ ...actual, [cuotaId]: { ...actual[cuotaId], [campo]: valor } as Borrador }));
  }

  function cambioDe(cuota: CuotaCxc): CambioCronogramaCxc | null {
    const borrador = borradores[cuota.id];
    if (!borrador) return null;
    const montoCambio = borrador.monto !== String(cuota.monto) ? borrador.monto : null;
    const fechaCambio = borrador.fecha !== cuota.fechaVencimiento ? borrador.fecha : null;
    if (montoCambio === null && fechaCambio === null) return null;
    return { cuotaId: cuota.id, monto: montoCambio, fechaVencimiento: fechaCambio };
  }

  async function guardar() {
    setError(null);
    const cambios: CambioCronogramaCxc[] = [];
    for (const cuota of documento.cuotas) {
      if (cuotaBloqueada(cuota)) continue;
      const cambio = cambioDe(cuota);
      if (cambio === null) continue;
      if (cambio.monto !== null && (!PATRON_MONTO.test(cambio.monto) || Number(cambio.monto) <= 0)) {
        setError("EL MONTO DE CADA CUOTA DEBE SER MAYOR A CERO");
        return;
      }
      cambios.push(cambio);
    }
    if (cambios.length === 0) {
      setError("NO HAY CAMBIOS QUE GUARDAR");
      return;
    }
    if (!cuadra) {
      setError("LA SUMA DE LAS CUOTAS DEBE IGUALAR EL TOTAL DEL DOCUMENTO");
      return;
    }
    try {
      for (const cambio of cambios) {
        await editar.mutateAsync(cambio);
      }
      toast.success("CRONOGRAMA ACTUALIZADO");
      onCerrar();
    } catch (fallo) {
      setError(mensajeErrorCxc(fallo));
    }
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={`EDITAR CRONOGRAMA ${documento.cabecera.numeroDocumento}`}
      description={`CUOTAS: ${documento.cuotas.length} · TOTAL DEL DOCUMENTO: ${formatearDinero(documento.cabecera.total)}`}
      size="lg"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={editar.isPending}>
            CANCELAR
          </AppButton>
          <AppButton onClick={() => void guardar()} loading={editar.isPending}>
            GUARDAR
          </AppButton>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {error ? <InfoPanel title="NO SE PUDO GUARDAR" tone="warning">{error}</InfoPanel> : null}
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-2 py-2 font-semibold"># CUOTA</th>
                <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                <th className="px-2 py-2 text-right font-semibold">$ CUOTA</th>
                <th className="px-2 py-2 font-semibold">ESTADO</th>
              </tr>
            </thead>
            <tbody>
              {documento.cuotas.map((cuota) => {
                const bloqueada = cuotaBloqueada(cuota);
                const borrador = borradores[cuota.id];
                const info = estadoInfo(cuota.estadoCuota);
                return (
                  <tr key={cuota.id} className="border-b border-border/60">
                    <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                    <td className="px-2 py-2">
                      <input
                        type="date"
                        aria-label={`FECHA VENCE CUOTA ${cuota.numeroCuota}`}
                        disabled={bloqueada}
                        value={borrador?.fecha ?? ""}
                        onChange={(evento) => actualizar(cuota.id, "fecha", evento.target.value)}
                        className="h-9 rounded-md border border-input bg-background px-2 text-sm disabled:opacity-60"
                      />
                    </td>
                    <td className="px-2 py-2 w-40">
                      <MoneyInput
                        id={`cronograma-monto-cxc-${cuota.id}`}
                        value={borrador?.monto ?? ""}
                        disabled={bloqueada}
                        onChange={(valor) => actualizar(cuota.id, "monto", valor)}
                      />
                    </td>
                    <td className="px-2 py-2 whitespace-nowrap">{info.label}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="text-sm">
          {`SUMA DEL CRONOGRAMA: ${formatearDinero(sumaCronograma)} · TOTAL: ${formatearDinero(documento.cabecera.total)} (${formatearNumero(documento.cuotas.length, 0)} CUOTAS)`}
        </p>
      </div>
    </AppModal>
  );
}
