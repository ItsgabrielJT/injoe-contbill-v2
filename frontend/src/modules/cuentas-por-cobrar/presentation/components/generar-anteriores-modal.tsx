"use client";

import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { InfoPanel } from "@/shared/components/info-panel";
import { formatearDinero, formatearNumero } from "@/shared/lib/formato";
import type { ClienteCxc, ResultadoAnterioresCxc } from "../../domain/entities";
import { CXC_KEY } from "../../domain/query-keys";
import { cuentasPorCobrarApi } from "../../infrastructure/cuentas-por-cobrar-api";
import { mensajeErrorCxc, useGenerarAnteriores, useVistaPreviaAnteriores } from "../hooks/use-cuentas-por-cobrar";

interface GenerarAnterioresModalProps {
  abierto: boolean;
  onCerrar: () => void;
}

/**
 * GENERAR CUENTAS ANTERIORES: crea una cuota por el total de cada factura autorizada que aún no tiene CxC.
 * Muestra vista previa (cantidad y total), cliente opcional, confirmación y el resultado {creadas, total}.
 */
export function GenerarAnterioresModal({ abierto, onCerrar }: Readonly<GenerarAnterioresModalProps>) {
  const [cliente, setCliente] = useState<ClienteCxc | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [resultado, setResultado] = useState<ResultadoAnterioresCxc | null>(null);
  const [error, setError] = useState<string | null>(null);
  const vistaPrevia = useVistaPreviaAnteriores(cliente?.id ?? null, abierto);
  const generar = useGenerarAnteriores();

  const cantidad = vistaPrevia.data?.cantidad ?? 0;
  const total = vistaPrevia.data?.total ?? 0;
  const sinPendientes = vistaPrevia.isSuccess && cantidad === 0;

  function cerrar() {
    if (generar.isPending) return;
    setCliente(null);
    setConfirmando(false);
    setResultado(null);
    setError(null);
    onCerrar();
  }

  function cambiarCliente(siguiente: ClienteCxc | null) {
    setCliente(siguiente);
    setConfirmando(false);
    setError(null);
    setResultado(null);
  }

  async function confirmar() {
    setError(null);
    try {
      const respuesta = await generar.mutateAsync(cliente?.id ?? null);
      setResultado(respuesta);
      setConfirmando(false);
      toast.success("Cuentas anteriores generadas");
    } catch (fallo) {
      setError(mensajeErrorCxc(fallo));
      setConfirmando(false);
    }
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) cerrar();
      }}
      title="Generar cuentas anteriores"
      description="Facturas autorizadas sin cuenta por cobrar. cada factura queda con una cuota por su total."
      size="md"
      footer={
        resultado ? (
          <AppButton onClick={cerrar}>Cerrar</AppButton>
        ) : confirmando ? (
          <>
            <AppButton variant="outline" onClick={() => setConfirmando(false)} disabled={generar.isPending}>
              Volver
            </AppButton>
            <AppButton onClick={() => void confirmar()} loading={generar.isPending}>
              Confirmar
            </AppButton>
          </>
        ) : (
          <>
            <AppButton variant="outline" onClick={cerrar}>
              Cancelar
            </AppButton>
            <AppButton onClick={() => setConfirmando(true)} disabled={!vistaPrevia.isSuccess || cantidad === 0}>
              Generar cuentas anteriores
            </AppButton>
          </>
        )
      }
    >
      <div className="flex flex-col gap-4">
        {error ? <InfoPanel title="No se pudo generar" tone="warning">{error}</InfoPanel> : null}

        {resultado ? (
          <InfoPanel title="Cuentas generadas" tone="success">
            {`Creadas: ${formatearNumero(resultado.creadas, 0)} · total: ${formatearDinero(resultado.total)}`}
          </InfoPanel>
        ) : (
          <>
            <FormField label="Cliente (opcional)" htmlFor="anteriores-cliente" hint="Sin cliente se generan para todas las facturas.">
              <AsyncSelect<ClienteCxc>
                id="anteriores-cliente"
                value={cliente?.id ?? null}
                selectedLabel={cliente ? `${cliente.identificacion} · ${cliente.nombre}` : null}
                onChange={cambiarCliente}
                fetcher={(busqueda) => cuentasPorCobrarApi.buscarClientes(busqueda)}
                getValue={(item) => item.id}
                getLabel={(item) => `${item.identificacion} · ${item.nombre}`}
                queryKey={[CXC_KEY, "clientes-anteriores"]}
                placeholder="Buscar cliente (3+ caracteres)…"
                uppercase
                clearable
              />
            </FormField>

            <dl className="grid gap-3 rounded-lg border border-border p-4 sm:grid-cols-2">
              <div className="flex flex-col gap-0.5">
                <dt className="text-xs text-muted-foreground">Facturas sin cuenta</dt>
                <dd className="text-lg font-semibold tabular-nums">{vistaPrevia.isPending ? "…" : formatearNumero(cantidad, 0)}</dd>
              </div>
              <div className="flex flex-col gap-0.5">
                <dt className="text-xs text-muted-foreground">Total a generar</dt>
                <dd className="text-lg font-semibold tabular-nums">{vistaPrevia.isPending ? "…" : formatearDinero(total)}</dd>
              </div>
            </dl>

            {sinPendientes ? <p className="text-sm text-muted-foreground">No hay facturas autorizadas pendientes de cuenta por cobrar.</p> : null}
            {vistaPrevia.isError ? <p className="text-sm text-destructive">No se pudo calcular la vista previa.</p> : null}

            {confirmando ? (
              <InfoPanel title="Confirme la generación" tone="warning">
                {`Se crearán ${formatearNumero(cantidad, 0)} cuentas por cobrar por ${formatearDinero(total)}. Esta acción no se puede deshacer desde esta pantalla.`}
              </InfoPanel>
            ) : null}
          </>
        )}
      </div>
    </AppModal>
  );
}
