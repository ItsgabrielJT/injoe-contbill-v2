import { obtenerLogoEmpresa } from "@/modules/configuracion/infrastructure/configuracion-api";
import { LOGO_SISTEMA } from "@/shared/lib/brand";

/** Evento global que se dispara tras subir o borrar el logo de la empresa. */
export const LOGO_EMPRESA_ACTUALIZADO_EVENT = "app:logo-empresa-actualizado";

export async function cargarLogoEmpresa(token: string): Promise<string> {
  try {
    return (await obtenerLogoEmpresa(token)) ?? LOGO_SISTEMA;
  } catch {
    return LOGO_SISTEMA;
  }
}
