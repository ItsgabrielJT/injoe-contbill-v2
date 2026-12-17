"use client";

import { useMemo, useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { InfoPanel } from "@/shared/components/info-panel";
import { MoneyInput } from "@/shared/components/money-input";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type { AsignacionNc, CuotaCompraNc, DetalleNc } from "../../domain/entities";
import { estadoCuotaInfo } from "../../domain/status";

interface ReasignarNcModalProps {
  abierto: boolean;
  onCerrar: () => void;
  detalle: DetalleNc;
  /** Cuotas de la compra de la nota (CxP). */
  cuotasCompra: CuotaCompraNc[];
  cargandoCuotas: boolean;
  guardando: boolean;
  error: string | null;
  onConfirmar: (asignaciones: AsignacionNc[]) => void;
}

/** Pasa un monto de texto a centavos enteros para comparar sin errores de coma flotante. */
function aCentavos(valor: string): number {
  if (valor.trim() === "") return 0;
  const numero = Number(valor);
  return Number.isFinite(numero) ? Math.round(numero * 100) : 0;
}

/**
 * Modal REASIGNAR: cambia las cuotas de la compra que descuenta la nota. La suma de los montos
 * debe ser igual al total de la nota. Arranca con la distribución actual.
 */
export function ReasignarNcModal({ abierto, onCerrar, detalle, cuotasCompra, cargandoCuotas, guardando, error, onConfirmar }: Readonly<ReasignarNcModalProps>) {
  const cuotasDisponibles = useMemo(() => cuotasCompra.filter((cuota) => cuota.estado !== "ANULADA"), [cuotasCompra]);

  const [montos, setMontos] = useState<Record<number, string>>(() =>
    Object.fromEntries(detalle.cuotas.map((cuota) => [cuota.cuotaId, String(cuota.monto)])),
  );

  const totalCentavos = Math.round(detalle.totales.total * 100);
  const asignadoCentavos = cuotasDisponibles.reduce((suma, cuota) => suma + aCentavos(montos[cuota.id] ?? ""), 0);
  const diferenciaCentavos = totalCentavos - asignadoCentavos;
  const cuadra = diferenciaCentavos === 0;

  function confirmar() {
    const asignaciones: AsignacionNc[] = cuotasDisponibles
      .filter((cuota) => aCentavos(montos[cuota.id] ?? "") > 0)
      .map((cuota) => ({ cuotaId: cuota.id, monto: montos[cuota.id] as string }));
    onConfirmar(asignaciones);
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente && !guardando) onCerrar();
      }}
      title={`Reasignar cuotas de la N/C ${detalle.numero}`}
      description={`La suma de los montos debe ser igual al total de la nota: ${formatearDinero(detalle.totales.total)}.`}
      size="lg"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            Cancelar
          </AppButton>
          <AppButton onClick={confirmar} loading={guardando} disabled={!cuadra || cargandoCuotas || cuotasDisponibles.length === 0}>
            Reasignar
          </AppButton>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {error ? (
          <InfoPanel title="No se pudo reasignar" tone="warning">
            {error}
          </InfoPanel>
        ) : null}
        {cargandoCuotas ? <p className="text-sm text-muted-foreground">Cargando cuotas de la compra…</p> : null}
        {!cargandoCuotas && cuotasDisponibles.length === 0 ? (
          <p className="text-sm text-muted-foreground">La compra no tiene cuotas vigentes para reasignar.</p>
        ) : null}
        {cuotasDisponibles.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold"># CUOTA</th>
                  <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                  <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                  <th className="px-2 py-2 font-semibold">ESTADO</th>
                  <th className="px-2 py-2 font-semibold">MONTO N/C</th>
                </tr>
              </thead>
              <tbody>
                {cuotasDisponibles.map((cuota) => {
                  const estado = estadoCuotaInfo(cuota.estado);
                  return (
                    <tr key={cuota.id} className="border-b border-border/60">
                      <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                      <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                      <td className="px-2 py-2">
                        <DocumentStatusChip tone={estado.tone} label={estado.label} />
                      </td>
                      <td className="px-2 py-2 min-w-40">
                        <MoneyInput
                          id={`reasignar-cuota-${cuota.id}`}
                          value={montos[cuota.id] ?? ""}
                          onChange={(valor) => setMontos((actuales) => ({ ...actuales, [cuota.id]: valor }))}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
        <dl className="grid gap-2 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-muted-foreground">Total de la N/C</dt>
            <dd className="tabular-nums">{formatearDinero(detalle.totales.total)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Asignado</dt>
            <dd className="tabular-nums">{formatearDinero(asignadoCentavos / 100)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Diferencia</dt>
            <dd className={cuadra ? "tabular-nums" : "tabular-nums text-destructive"}>{formatearDinero(diferenciaCentavos / 100)}</dd>
          </div>
        </dl>
      </div>
    </AppModal>
  );
}
