"use client";

import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal, type AppModalSize } from "@/shared/components/app-modal";

interface Props {
  abierto: boolean;
  onCerrar: () => void;
  titulo: string;
  formId: string;
  guardando: boolean;
  tamano?: AppModalSize;
  children: ReactNode;
}

/** Modal de alta y edición de catálogos. El botón GUARDAR envía el formulario por su id. */
export function CatalogoFormModal({ abierto, onCerrar, titulo, formId, guardando, tamano = "md", children }: Props) {
  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={titulo}
      size={tamano}
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            CANCELAR
          </AppButton>
          <AppButton type="submit" form={formId} loading={guardando}>
            GUARDAR
          </AppButton>
        </>
      }
    >
      {children}
    </AppModal>
  );
}
