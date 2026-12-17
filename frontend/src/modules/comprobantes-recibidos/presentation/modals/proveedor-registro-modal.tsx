"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { useGruposProveedorOpciones, useRegistrarProveedores } from "../hooks/use-registro-proveedores";
import { aRegistroProveedor, borradorDesdeEmisor, errorBorrador, type ProveedorBorrador } from "../forms/proveedor-borrador";
import { ProveedorBorradorFields } from "../forms/proveedor-borrador-fields";
import { mensajeError } from "../errors";

export interface ProveedorRegistroModalProps {
  open: boolean;
  /** RUC emisor en rojo sobre el que se hizo clic. */
  identificacion: string;
  razonSocial: string | null;
  onClose: () => void;
  onRegistrado?: () => void;
}

/** Registro individual de un RUC emisor no registrado (chip rojo). */
export function ProveedorRegistroModal({ open, identificacion, razonSocial, onClose, onRegistrado }: Readonly<ProveedorRegistroModalProps>) {
  const registrar = useRegistrarProveedores();
  const grupos = useGruposProveedorOpciones();
  const [borrador, setBorrador] = useState<ProveedorBorrador>(() =>
    borradorDesdeEmisor({ identificacion, razonSocial, direccion: null }),
  );

  function enviar() {
    const error = errorBorrador(borrador);
    if (error !== null) {
      setBorrador({ ...borrador, error });
      return;
    }
    registrar.mutate([aRegistroProveedor(borrador)], {
      onSuccess: (resultados) => {
        const fila = resultados[0];
        if (fila?.ok) {
          onRegistrado?.();
          onClose();
          return;
        }
        setBorrador({ ...borrador, error: fila?.motivo ?? "No se pudo registrar el proveedor" });
      },
    });
  }

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) onClose();
      }}
      title="Registrar proveedor"
      description="Guarda este RUC emisor como proveedor de la empresa."
      size="lg"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onClose} disabled={registrar.isPending} className="ml-auto">
            Cancelar
          </AppButton>
          <AppButton type="button" loading={registrar.isPending} onClick={enviar}>
            Registrar proveedor
          </AppButton>
        </>
      }
    >
      <ProveedorBorradorFields
        borrador={borrador}
        idPrefix="proveedor-individual"
        grupoOpciones={grupos.opciones}
        onChange={(cambio) => setBorrador({ ...borrador, ...cambio, error: null })}
      />
      {registrar.isError && borrador.error === null ? (
        <p className="mt-3 text-xs text-destructive">{mensajeError(registrar.error)}</p>
      ) : null}
    </AppModal>
  );
}
