"use client";

import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";

export interface EliminarComprobanteConfirmProps {
  open: boolean;
  numeroDocumento: string;
  cargando: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
}

/** Confirmación de borrado de un comprobante pendiente (borrado duro de cabecera e ítems). */
export function EliminarComprobanteConfirm({ open, numeroDocumento, cargando, onOpenChange, onConfirm }: Readonly<EliminarComprobanteConfirmProps>) {
  return (
    <AppConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Eliminar comprobante"
      description={`Se eliminarán el comprobante ${numeroDocumento} y sus ítems. Esta acción no se puede deshacer.`}
      confirmLabel="Eliminar"
      tone="danger"
      loading={cargando}
      onConfirm={onConfirm}
    />
  );
}
