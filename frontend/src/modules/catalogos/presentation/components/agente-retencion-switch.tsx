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
        toast.success(valor ? "EMPRESA MARCADA COMO AGENTE DE RETENCIÓN" : "EMPRESA YA NO ES AGENTE DE RETENCIÓN");
        setPendiente(null);
      },
      onError: (error) => {
        const texto = error instanceof ApiError ? error.message : "NO SE PUDO GUARDAR LA CONFIGURACIÓN";
        toast.error(aMayusculas(texto) ?? "");
        setPendiente(null);
      },
    });
  }

  return (
    <>
      <section className="flex flex-col gap-3 rounded-2xl border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-1">
          <p className="text-sm font-medium uppercase text-foreground">EMPRESA AGENTE DE RETENCIÓN</p>
          <p className="text-xs uppercase text-muted-foreground">INDICA SI LA EMPRESA ACTÚA COMO AGENTE DE RETENCIÓN.</p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge active={activo} activeLabel="SÍ" inactiveLabel="NO" />
          <Switch
            aria-label="EMPRESA AGENTE DE RETENCIÓN"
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
        title="EMPRESA AGENTE DE RETENCIÓN"
        description={
          pendiente
            ? "¿CONFIRMA QUE LA EMPRESA ES AGENTE DE RETENCIÓN?"
            : "¿CONFIRMA QUE LA EMPRESA DEJA DE SER AGENTE DE RETENCIÓN?"
        }
        confirmLabel="CONFIRMAR"
        loading={guardar.isPending}
        onConfirm={confirmar}
      />
    </>
  );
}
