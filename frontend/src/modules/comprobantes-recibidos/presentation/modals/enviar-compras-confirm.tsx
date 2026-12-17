"use client";

import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";

export interface EnviarComprasConfirmProps {
  open: boolean;
  cantidad: number;
  cargando: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
}

/** Confirmación antes de crear los borradores de compra. */
export function EnviarComprasConfirm({ open, cantidad, cargando, onOpenChange, onConfirm }: Readonly<EnviarComprasConfirmProps>) {
  return (
    <AppConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Enviar a compras"
      description={`Se crearán borradores de compra para ${cantidad} comprobante(s). Los que no tengan proveedor registrado o no estén homologados se omitirán.`}
      confirmLabel="Enviar a compras"
      loading={cargando}
      onConfirm={onConfirm}
    />
  );
}
