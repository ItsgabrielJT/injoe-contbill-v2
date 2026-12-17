"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { StatusBadge } from "@/shared/components/status-badge";
import { Switch } from "@/shared/components/ui/switch";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { guardarAgenteRetencion, obtenerAgenteRetencion } from "@/modules/catalogos/infrastructure/catalogos-api";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";

const CLAVE = ["configuracion", "agente-retencion"] as const;

/** Interruptor EMPRESA AGENTE DE RETENCIÓN con confirmación antes de guardar. */
export function AgenteRetencionSwitch() {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const [pendiente, setPendiente] = useState<boolean | null>(null);

  const consulta = useQuery({
    queryKey: CLAVE,
    queryFn: () => obtenerAgenteRetencion(token),
    enabled: token !== "",
  });

  const guardar = useMutation({
    mutationFn: (valor: boolean) => guardarAgenteRetencion(token, valor),
  });

  const activo = consulta.data ?? false;

  function confirmar() {
    if (pendiente === null) return;
    guardar.mutate(pendiente, {
      onSuccess: (valor) => {
        queryClient.setQueryData(CLAVE, valor);
        toast.success(valor ? "Empresa marcada como agente de retención" : "Empresa ya no es agente de retención");
        setPendiente(null);
      },
      onError: (error) => {
        const texto = error instanceof ApiError ? error.message : "No se pudo guardar la configuración";
        toast.error(aMayusculas(texto) ?? "");
        setPendiente(null);
      },
    });
  }

  return (
    <>
      <section className="flex flex-col gap-3 rounded-2xl border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-1">
          <p className="text-sm font-medium text-foreground">Empresa agente de retención</p>
          <p className="text-xs text-muted-foreground">Indica si la empresa actúa como agente de retención.</p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge active={activo} activeLabel="SÍ" inactiveLabel="NO" />
          <Switch
            aria-label="Empresa agente de retención"
            checked={activo}
            disabled={consulta.isPending || guardar.isPending || token === ""}
            onCheckedChange={(valor) => setPendiente(valor)}
          />
        </div>
      </section>
      <AppConfirmDialog
        open={pendiente !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setPendiente(null);
        }}
        title="Empresa agente de retención"
        description={
          pendiente
            ? "¿confirma que la empresa es agente de retención?"
            : "¿confirma que la empresa deja de ser agente de retención?"
        }
        confirmLabel="Confirmar"
        loading={guardar.isPending}
        onConfirm={confirmar}
      />
    </>
  );
}
