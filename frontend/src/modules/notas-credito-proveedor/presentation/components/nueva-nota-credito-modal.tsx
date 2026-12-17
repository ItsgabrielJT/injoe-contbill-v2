"use client";

import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import type { CompraOpcionNc, DetalleNc, NotaCreditoInput } from "../../domain/entities";
import { mensajeErrorNc, useAccionesNc } from "../hooks/use-notas-credito";
import { NotaCreditoForm } from "../forms/nota-credito-form";

const FORM_ID = "formulario-nota-credito-proveedor";

interface NuevaNotaCreditoModalProps {
  abierto: boolean;
  onCerrar: () => void;
  /** Borrador a editar. Sin valor, el modal crea una nota nueva. */
  detalle?: DetalleNc | null;
  /** Compra PROCESADA preseleccionada al crear (p. ej. desde el drawer de compra). */
  compraInicial?: CompraOpcionNc | null;
  /** Se llama con el id de la nota guardada. */
  onGuardada?: (id: number) => void;
}

/** Modal de alta y edición de borrador de nota de crédito de proveedor. */
export function NuevaNotaCreditoModal({ abierto, onCerrar, detalle = null, compraInicial = null, onGuardada }: Readonly<NuevaNotaCreditoModalProps>) {
  const acciones = useAccionesNc();
  const editando = detalle !== null;

  function guardar(input: NotaCreditoInput) {
    acciones.guardar.mutate(
      { id: detalle?.id ?? null, input },
      {
        onSuccess: (guardada) => {
          toast.success(editando ? "BORRADOR ACTUALIZADO" : "BORRADOR CREADO");
          onCerrar();
          onGuardada?.(guardada.id);
        },
        onError: (error) => toast.error(mensajeErrorNc(error)),
      },
    );
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente && !acciones.guardar.isPending) onCerrar();
      }}
      title={editando ? "EDITAR BORRADOR DE N/C" : "NUEVA NOTA DE CRÉDITO"}
      description="LA N/C SE APLICA A LAS CUOTAS DE LA COMPRA AL PROCESARLA."
      size="xl"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={acciones.guardar.isPending}>
            CANCELAR
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={acciones.guardar.isPending}>
            GUARDAR
          </AppButton>
        </>
      }
    >
      {abierto ? (
        <NotaCreditoForm
          key={editando ? `editar-${detalle?.id}` : `crear-${compraInicial?.id ?? "nueva"}`}
          formId={FORM_ID}
          detalle={detalle}
          compraInicial={compraInicial}
          onSubmit={guardar}
        />
      ) : null}
    </AppModal>
  );
}
