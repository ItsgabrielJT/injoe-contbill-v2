"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import type { DetallesNotaInput, DetalleNota } from "../../domain/entities";

const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const PATRON_AUTORIZACION = /^(\d{10}|\d{37}|\d{49})$/;
const FORM_ID = "formulario-detalles-nota";

const esquema = z.object({
  notas: z.string().max(1000, "MÁXIMO 1000 CARACTERES"),
  numeroAutorizacion: z.string().trim().refine((valor) => valor === "" || PATRON_AUTORIZACION.test(valor), "LA AUTORIZACIÓN DEBE TENER 10, 37 O 49 DÍGITOS"),
  fechaAutorizacion: z.string().refine((valor) => valor === "" || PATRON_FECHA.test(valor), "FECHA NO VÁLIDA"),
});

type Valores = z.infer<typeof esquema>;

interface EditarDetallesNotaModalProps {
  abierto: boolean;
  onCerrar: () => void;
  detalle: DetalleNota;
  guardando: boolean;
  error: string | null;
  onConfirmar: (datos: DetallesNotaInput) => void;
}

/** Modal EDITAR DETALLES: notas, autorización SRI y su fecha de una nota ya procesada. */
export function EditarDetallesNotaModal({ abierto, onCerrar, detalle, guardando, error, onConfirmar }: Readonly<EditarDetallesNotaModalProps>) {
  const { register, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: {
      notas: detalle.notas ?? "",
      numeroAutorizacion: detalle.numeroAutorizacion ?? "",
      fechaAutorizacion: detalle.fechaAutorizacionSri ? detalle.fechaAutorizacionSri.slice(0, 10) : "",
    },
  });
  const errores = formState.errors;

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente && !guardando) onCerrar();
      }}
      title={`EDITAR DETALLES DE LA NOTA ${detalle.numeroNota}`}
      description="NOTAS, AUTORIZACIÓN DEL SRI Y SU FECHA. LAS CUOTAS NO CAMBIAN."
      size="md"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            CANCELAR
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={guardando}>
            GUARDAR
          </AppButton>
        </>
      }
    >
      <form
        id={FORM_ID}
        noValidate
        className="grid gap-4"
        onSubmit={handleSubmit((valores) =>
          onConfirmar({
            notas: valores.notas.trim() === "" ? null : valores.notas.trim().toUpperCase(),
            numeroAutorizacion: valores.numeroAutorizacion === "" ? null : valores.numeroAutorizacion,
            fechaAutorizacionSri: valores.fechaAutorizacion === "" ? null : valores.fechaAutorizacion,
          }),
        )}
      >
        {error ? <InfoPanel title="NO SE PUDO GUARDAR" tone="warning">{error}</InfoPanel> : null}
        <TextField
          id="detalles-nota-autorizacion"
          label="NÚM. AUTORIZACIÓN SRI"
          uppercase
          inputMode="numeric"
          hint="10, 37 O 49 DÍGITOS"
          error={errores.numeroAutorizacion?.message}
          {...register("numeroAutorizacion")}
        />
        <label htmlFor="detalles-nota-fecha" className="grid gap-1.5 text-sm font-medium">
          FECHA DE AUTORIZACIÓN SRI
          <input id="detalles-nota-fecha" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm font-normal" {...register("fechaAutorizacion")} />
          {errores.fechaAutorizacion ? <span className="text-xs text-destructive">{errores.fechaAutorizacion.message}</span> : null}
        </label>
        <TextareaField id="detalles-nota-notas" label="NOTAS" uppercase rows={3} maxLength={1000} error={errores.notas?.message} {...register("notas")} />
      </form>
    </AppModal>
  );
}
