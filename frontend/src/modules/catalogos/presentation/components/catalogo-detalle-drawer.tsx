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
              EDITAR
            </AppButton>
            <AppButton variant="secondary" loading={cambiandoEstado} onClick={onCambiarEstado}>
              {registro.activo ? "DESACTIVAR" : "ACTIVAR"}
            </AppButton>
            <AppButton variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={onEliminar}>
              ELIMINAR
            </AppButton>
          </div>
        ) : undefined
      }
    >
      {cargando ? <p className="text-sm uppercase text-muted-foreground">CARGANDO…</p> : null}
      {error ? (
        <Alert variant="destructive">
          <AlertDescription className="uppercase">{error}</AlertDescription>
        </Alert>
      ) : null}
      {!cargando && registro ? (
        <div className="flex flex-col gap-5">
          <div>
            <StatusBadge active={registro.activo} />
          </div>
          <dl className="grid gap-3 sm:grid-cols-2">
            {campos(registro).map((campo) => {
              const vacio = campo.valor === null || campo.valor === undefined || campo.valor === "";
              return (
                <div key={campo.etiqueta} className="flex flex-col gap-0.5">
                  <dt className="text-xs uppercase text-muted-foreground">{campo.etiqueta}</dt>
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
