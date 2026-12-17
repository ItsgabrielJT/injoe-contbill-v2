"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

/** Intervalo de consulta del progreso del job (CRITERIO-1.3). */
export const INTERVALO_PROGRESO_MS = 2000;

/** Clave de la consulta de jobs activos (la invalidan las cargas nuevas). */
export const JOBS_ACTIVOS_KEY = [COMPROBANTES_KEY, "jobs-importacion", "activos"] as const;

/** Jobs PENDIENTE o EN_CURSO de la empresa. Mientras haya alguno, consulta cada 2 s. */
export function useJobsActivos() {
  return useQuery({
    queryKey: JOBS_ACTIVOS_KEY,
    queryFn: () => comprobantesApi.listarJobs(),
    refetchInterval: (query) => (query.state.data && query.state.data.length > 0 ? INTERVALO_PROGRESO_MS : false),
  });
}

/** Estado de un job de carga. Consulta cada 2 s mientras el job no está COMPLETADO. */
export function useJobImportacion(jobId: number) {
  return useQuery({
    queryKey: [COMPROBANTES_KEY, "job", jobId],
    queryFn: () => comprobantesApi.obtenerJob(jobId),
    refetchInterval: (query) => {
      const job = query.state.data;
      return job && job.estado !== "COMPLETADO" ? INTERVALO_PROGRESO_MS : false;
    },
  });
}

/** Carga del TXT: crea el job en segundo plano (202) y refresca los jobs activos para mostrar su panel. */
export function useImportarTxt() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (archivo: File) => comprobantesApi.importarTxt(archivo),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: JOBS_ACTIVOS_KEY });
    },
  });
}

/** Reintenta las líneas ERROR del job (pasan a PENDIENTE y el job se relanza). */
export function useReintentarFallidos() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: number) => comprobantesApi.reintentarFallidos(jobId),
    onSuccess: async (_data, jobId) => {
      toast.success("Reintentando líneas con error");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: [COMPROBANTES_KEY, "job", jobId] }),
        queryClient.invalidateQueries({ queryKey: JOBS_ACTIVOS_KEY }),
      ]);
    },
    onError: (error) => toast.error(mensajeError(error)),
  });
}
