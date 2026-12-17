"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { TextField } from "@/shared/components/text-field";
import type { ProcesarNotaInput } from "../../domain/entities";

const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const PATRON_AUTORIZACION = /^(\d{10}|\d{37}|\d{49})$/;

const esquema = z.object({
  numeroAutorizacion: z
    .string()
    .trim()
    .regex(PATRON_AUTORIZACION, "La autorización debe tener 10, 37 o 49 dígitos"),
  fechaAutorizacion: z.string().regex(PATRON_FECHA, "Ingrese la fecha de autorización"),
  fechaVencimiento: z.string(),
  fechaPago: z.string(),
});

type Valores = z.infer<typeof esquema>;

interface ProcesarNotaModalProps {
  abierto: boolean;
  onCerrar: () => void;
  numeroNota: string;
  guardando: boolean;
  onConfirmar: (datos: ProcesarNotaInput) => void;
}

const FORM_ID = "formulario-procesar-nota";

/** Modal PROCESAR: pide la autorización del SRI, su fecha y, opcionales, vencimiento y fecha de pago. El backend crea las cuotas CxP. */
export function ProcesarNotaModal({ abierto, onCerrar, numeroNota, guardando, onConfirmar }: Readonly<ProcesarNotaModalProps>) {
  const { register, handleSubmit, formState, reset } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: { numeroAutorizacion: "", fechaAutorizacion: "", fechaVencimiento: "", fechaPago: "" },
  });
  const errores = formState.errors;

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) {
          reset();
          onCerrar();
        }
      }}
      title={`Procesar nota ${numeroNota}`}
      description="Autorización del SRI y fechas. al procesar se crean las cuotas por pagar."
      size="sm"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            Cancelar
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={guardando}>
            Procesar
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
            numeroAutorizacion: valores.numeroAutorizacion,
            fechaAutorizacionSri: valores.fechaAutorizacion,
            fechaVencimiento: valores.fechaVencimiento === "" ? null : valores.fechaVencimiento,
            fechaPago: valores.fechaPago === "" ? null : valores.fechaPago,
          }),
        )}
      >
        <TextField
          id="procesar-nota-autorizacion"
          label="Núm. autorización SRI"
          required
          inputMode="numeric"
          hint="10, 37 o 49 dígitos"
          error={errores.numeroAutorizacion?.message}
          {...register("numeroAutorizacion")}
        />
        <label htmlFor="procesar-nota-fecha" className="grid gap-1.5 text-sm font-medium">
          FECHA DE AUTORIZACIÓN SRI *
          <input id="procesar-nota-fecha" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm font-normal" {...register("fechaAutorizacion")} />
          {errores.fechaAutorizacion ? <span className="text-xs text-destructive">{errores.fechaAutorizacion.message}</span> : null}
        </label>
        <label htmlFor="procesar-nota-vencimiento" className="grid gap-1.5 text-sm font-medium">
          Fecha de vencimiento
          <input id="procesar-nota-vencimiento" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm font-normal" {...register("fechaVencimiento")} />
        </label>
        <label htmlFor="procesar-nota-pago" className="grid gap-1.5 text-sm font-medium">
          Fecha de pago
          <input id="procesar-nota-pago" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm font-normal" {...register("fechaPago")} />
        </label>
      </form>
    </AppModal>
  );
}
