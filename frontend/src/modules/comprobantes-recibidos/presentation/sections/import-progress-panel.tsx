"use client";

import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AppButton } from "@/shared/components/app-button";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { useJobImportacion, useReintentarFallidos } from "../hooks/use-import-job";

export interface ImportProgressPanelProps {
  jobId: number;
  /** Quita el job de la lista recordada (solo cuando terminó o el usuario lo cierra). */
  onDismiss: (jobId: number) => void;
}

/** Panel de progreso de un job de carga TXT. Consulta cada 2 s mientras no está COMPLETADO. */
export function ImportProgressPanel({ jobId, onDismiss }: Readonly<ImportProgressPanelProps>) {
  const queryClient = useQueryClient();
  const job = useJobImportacion(jobId);
  const reintentar = useReintentarFallidos();
  const ultimoProcesado = useRef<number | null>(null);
  const yaTerminado = useRef(false);
  const data = job.data;

  // Mientras avanza, el listado se refresca para trabajar con los comprobantes ya cargados.
  // Al pasar a COMPLETADO se invalida el listado una vez para que muestre el resultado final.
  useEffect(() => {
    if (!data) return;
    const procesados = data.cargados + data.omitidos + data.errores;
    if (ultimoProcesado.current !== null && ultimoProcesado.current !== procesados) {
      void queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY, "list"] });
    }
    ultimoProcesado.current = procesados;
    const terminado = data.estado === "COMPLETADO";
    if (terminado && !yaTerminado.current) {
      void queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY, "list"] });
    }
    yaTerminado.current = terminado;
  }, [data, queryClient]);

  if (!data) {
    return (
      <section className="rounded-xl border border-border bg-card p-4 text-sm text-muted-foreground" aria-busy="true">
        Cargando progreso
      </section>
    );
  }

  const terminado = data.estado === "COMPLETADO";
  const procesados = data.cargados + data.omitidos + data.errores;
  const porcentaje = data.total > 0 ? Math.min(100, Math.round((procesados / data.total) * 100)) : terminado ? 100 : 0;

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-border bg-card p-4" aria-label="Progreso de la carga">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 flex-col">
          <span className="text-sm font-semibold">Carga de TXT</span>
          <span className="truncate text-xs uppercase text-muted-foreground">{data.nombreArchivo}</span>
        </div>
        <span className={terminado ? "chip chip--success" : "chip chip--info"}>{terminado ? "Completada" : "En curso"}</span>
      </div>

      <div
        className="h-2 w-full overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={porcentaje}
      >
        <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${porcentaje}%` }} />
      </div>

      <div className="grid grid-cols-3 gap-3 text-sm">
        <Contador etiqueta="Cargadas" valor={data.cargados} />
        <Contador etiqueta="Omitidas" valor={data.omitidos} />
        <Contador etiqueta="Errores" valor={data.errores} peligro={data.errores > 0} />
      </div>

      {data.lineasError.length > 0 ? (
        <ul className="flex max-h-40 flex-col gap-1 overflow-y-auto rounded-lg border border-border p-2 text-xs">
          {data.lineasError.map((linea) => (
            <li key={linea.id} className="flex flex-wrap justify-between gap-2">
              <span className="break-all uppercase">{linea.claveAcceso}</span>
              <span className="text-destructive">{linea.motivo ?? "Error"}</span>
            </li>
          ))}
        </ul>
      ) : null}

      <div className="flex flex-wrap justify-end gap-2">
        <AppButton
          type="button"
          variant="outline"
          size="sm"
          disabled={!terminado || data.errores === 0}
          loading={reintentar.isPending}
          onClick={() => reintentar.mutate(jobId)}
        >
          Reintentar fallidos
        </AppButton>
        {terminado ? (
          <AppButton type="button" variant="ghost" size="sm" onClick={() => onDismiss(jobId)}>
            Cerrar
          </AppButton>
        ) : null}
      </div>
    </section>
  );
}

function Contador({ etiqueta, valor, peligro = false }: Readonly<{ etiqueta: string; valor: number; peligro?: boolean }>) {
  return (
    <div className="flex flex-col rounded-lg border border-border px-3 py-2">
      <span className="text-xs text-muted-foreground">{etiqueta}</span>
      <span className={peligro ? "text-lg font-semibold text-destructive" : "text-lg font-semibold"}>{valor}</span>
    </div>
  );
}
