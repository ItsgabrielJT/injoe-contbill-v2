"use client";

/**
 * Permisos del kit compartido. El destino aún no expone una lista de permisos en la sesión:
 * mientras tanto estas comprobaciones conceden todo y la autorización real la aplica el backend.
 * Cuando exista la lista de permisos en la sesión, reemplazar el cuerpo de este hook.
 */
export interface UsePermissionsResult {
  can: (code: string) => boolean;
  canAny: (codes: readonly string[]) => boolean;
  canAll: (codes: readonly string[]) => boolean;
  isSuperAdmin: boolean;
}

export function usePermissions(): UsePermissionsResult {
  return {
    can: () => true,
    canAny: () => true,
    canAll: () => true,
    isSuperAdmin: true,
  };
}
