"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState, type ReactNode } from "react";
import { Loader2Icon } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppButton } from "@/shared/components/app-button";
import { TextareaField } from "@/shared/components/textarea-field";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/shared/components/ui/alert-dialog";

const REASON_MAX = 500;

const voidSchema = z.object({
  reason: z
    .string()
    .trim()
    .min(1, "El motivo de anulación es obligatorio")
    .max(REASON_MAX, `Máximo ${REASON_MAX} caracteres`),
});

type VoidFormValues = z.input<typeof voidSchema>;

export interface VoidReasonDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Título del diálogo, p. ej. "¿Anular nota de venta?". */
  title: string;
  /** Texto explicativo de qué pasa al anular. */
  description: string;
  /** Texto del botón de confirmación, p. ej. "Anular nota". */
  confirmLabel: string;
  /** Aviso destacado opcional bajo el texto (p. ej. efectos colaterales de la anulación). */
  warning?: ReactNode;
  /** Deshabilita solo el botón de confirmación (p. ej. mientras carga datos necesarios). Default false. */
  confirmDisabled?: boolean;
  /** Etiqueta del campo de motivo. */
  reasonLabel?: string;
  /** Prefijo de los ids del formulario y del campo (evita colisiones si hay varios diálogos). */
  idPrefix?: string;
  loading: boolean;
  /** Error de la acción (p. ej. 409 del backend). Se muestra dentro del diálogo; el padre decide si lo cierra. */
  error?: string | null;
  /** Recibe el motivo ya validado. El padre cierra el diálogo al terminar. */
  onConfirm: (reason: string) => void;
}

/** Diálogo de anulación con motivo obligatorio. Los textos los fija el módulo que lo usa. */
export function VoidReasonDialog({
  open,
  onOpenChange,
  title: liveTitle,
  description: liveDescription,
  confirmLabel: liveConfirmLabel,
  warning,
  confirmDisabled = false,
  reasonLabel: liveReasonLabel = "Motivo de anulación",
  idPrefix = "void-reason",
  loading,
  error,
  onConfirm,
}: Readonly<VoidReasonDialogProps>) {
  const { register, handleSubmit, reset, formState } = useForm<VoidFormValues>({
    resolver: zodResolver(voidSchema),
    defaultValues: { reason: "" },
  });

  // Mientras está abierto se muestran los textos actuales; al cerrar se congelan los últimos,
  // para que el diálogo no cambie de texto durante la animación de cierre (p. ej. al quitar el id).
  const liveTexts = {
    title: liveTitle,
    description: liveDescription,
    confirmLabel: liveConfirmLabel,
    reasonLabel: liveReasonLabel,
  };
  const [frozen, setFrozen] = useState(liveTexts);
  if (
    open &&
    (frozen.title !== liveTexts.title ||
      frozen.description !== liveTexts.description ||
      frozen.confirmLabel !== liveTexts.confirmLabel ||
      frozen.reasonLabel !== liveTexts.reasonLabel)
  ) {
    setFrozen(liveTexts);
  }
  const { title, description, confirmLabel, reasonLabel } = open ? liveTexts : frozen;

  const formId = `${idPrefix}-form`;

  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (loading) {
          return;
        }
        if (!next) {
          reset({ reason: "" });
        }
        onOpenChange(next);
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
        </AlertDialogHeader>

        {warning ? (
          <div role="note" className="rounded-lg border border-warning/30 bg-warning-soft/50 px-3 py-2 text-sm text-foreground">
            {warning}
          </div>
        ) : null}

        {error ? (
          <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {error}
          </div>
        ) : null}

        <form noValidate id={formId} onSubmit={handleSubmit((values) => onConfirm(values.reason.trim()))}>
          <TextareaField
            id={`${idPrefix}-motivo`}
            label={reasonLabel}
            required
            rows={3}
            maxLength={REASON_MAX}
            {...register("reason")}
            error={formState.errors.reason?.message}
          />
        </form>

        <AlertDialogFooter>
          <AlertDialogCancel disabled={loading}>Cancelar</AlertDialogCancel>
          <AppButton type="submit" variant="danger" form={formId} disabled={loading || confirmDisabled}>
            {loading ? <Loader2Icon className="animate-spin" aria-hidden="true" /> : null}
            {confirmLabel}
          </AppButton>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
