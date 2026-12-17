"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { AuditSection } from "@/shared/components/audit-section";
import { StatusBadge } from "@/shared/components/status-badge";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import type { RegistroCatalogo } from "@/modules/catalogos/domain/entities";

export interface CampoDetalle {
  etiqueta: string;
  valor: ReactNode;
}

interface Props<T extends RegistroCatalogo> {
  abierto: boolean;
  onCerrar: () => void;
  titulo: string;
  descripcion: string;
  registro: T | undefined;
  cargando: boolean;
  error: string | null;
  campos: (registro: T) => CampoDetalle[];
  cambiandoEstado: boolean;
  /** Registro protegido: solo EDITAR en el footer. */
  protegido?: boolean;
  avisoProtegido?: string;
  onEditar: () => void;
  onCambiarEstado: () => void;
  onEliminar: () => void;
}

/** Drawer de detalle de un registro de catálogo, con EDITAR, ACTIVAR/DESACTIVAR y ELIMINAR dentro. */
export function CatalogoDetalleDrawer<T extends RegistroCatalogo>({
  abierto,
  onCerrar,
  titulo,
  descripcion,
  registro,
  cargando,
  error,
  campos,
  cambiandoEstado,
  protegido = false,
  avisoProtegido,
  onEditar,
  onCambiarEstado,
  onEliminar,
}: Props<T>) {
  return (
    <AppDrawer
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={titulo}
      description={descripcion}
      width="md"
      footer={
        registro ? (
          <div className="flex w-full flex-wrap justify-end gap-2">
            <AppButton variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={onEditar}>
              Editar
            </AppButton>
            {protegido ? null : (
              <>
                <AppButton variant="secondary" loading={cambiandoEstado} onClick={onCambiarEstado}>
                  {registro.activo ? "Desactivar" : "Activar"}
                </AppButton>
                <AppButton variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={onEliminar}>
                  Eliminar
                </AppButton>
              </>
            )}
          </div>
        ) : undefined
      }
    >
      {cargando ? <p className="text-sm text-muted-foreground">Cargando…</p> : null}
      {error ? (
        <Alert variant="destructive">
          <AlertDescription className="">{error}</AlertDescription>
        </Alert>
      ) : null}
      {!cargando && registro ? (
        <div className="flex flex-col gap-5">
          {protegido && avisoProtegido ? <p className="text-xs text-muted-foreground">{avisoProtegido}</p> : null}
          <div>
            <StatusBadge active={registro.activo} />
          </div>
          <dl className="grid gap-3 sm:grid-cols-2">
            {campos(registro).map((campo) => {
              const vacio = campo.valor === null || campo.valor === undefined || campo.valor === "";
              return (
                <div key={campo.etiqueta} className="flex flex-col gap-0.5">
                  <dt className="text-xs text-muted-foreground">{campo.etiqueta}</dt>
                  <dd className="text-sm uppercase text-foreground">{vacio ? "—" : campo.valor}</dd>
                </div>
              );
            })}
          </dl>
          <AuditSection
            audit={{
              createdByName: registro.creadoPor,
              createdAt: registro.creadoEn,
              updatedByName: registro.actualizadoPor,
              updatedAt: registro.actualizadoEn,
              deletedByName: registro.eliminadoPor,
              deletedAt: registro.eliminadoEn,
            }}
          />
        </div>
      ) : null}
    </AppDrawer>
  );
}
