import { isApiError } from "@/shared/infrastructure/http/http-error";

const ERROR_GENERICO = "No se pudo completar la operación. Inténtelo de nuevo.";

/** Texto de error para toasts y avisos (mensaje del backend si existe). */
export function mensajeError(error: unknown): string {
  return isApiError(error) ? error.message : ERROR_GENERICO;
}
