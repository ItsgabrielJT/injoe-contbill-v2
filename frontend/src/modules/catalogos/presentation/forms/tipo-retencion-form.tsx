"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import type { TipoRetencion, TipoRetencionInput } from "@/modules/catalogos/domain/entities";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  tipo: z.enum(["RENTA", "IVA"]),
  codigoSri: z.string().trim().min(1, "EL CÓDIGO SRI ES OBLIGATORIO").max(10, "MÁXIMO 10 CARACTERES"),
  nombre: z.string().trim().min(1, "EL NOMBRE ES OBLIGATORIO").max(255, "MÁXIMO 255 CARACTERES"),
  porcentaje: z
    .string()
    .refine((valor) => valor !== "" && Number(valor) >= 0 && Number(valor) <= 100, "ENTRE 0 Y 100"),
});

type Valores = z.infer<typeof esquema>;

const OPCIONES_TIPO = [
  { value: "RENTA" as const, label: "RENTA" },
  { value: "IVA" as const, label: "IVA" },
];

export function TipoRetencionForm({ formId, registro, onSubmit }: FormularioCatalogoProps<TipoRetencion, TipoRetencionInput>) {
  const { register, control, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: {
      tipo: registro?.tipo ?? "RENTA",
      codigoSri: registro?.codigoSri ?? "",
      nombre: registro?.nombre ?? "",
      porcentaje: registro ? String(registro.porcentaje) : "",
    },
  });
  const errores = formState.errors;

  return (
    <form
      id={formId}
      noValidate
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={handleSubmit((valores) =>
        onSubmit({
          tipo: valores.tipo,
          codigoSri: valores.codigoSri,
          porcentaje: Number(valores.porcentaje),
          nombre: valores.nombre,
        }),
      )}
    >
      <FormField label="TIPO" htmlFor="tipo-retencion-tipo" required error={errores.tipo?.message}>
        <Controller
          control={control}
          name="tipo"
          render={({ field }) => (
            <SimpleSelect
              id="tipo-retencion-tipo"
              options={OPCIONES_TIPO}
              value={field.value}
              onChange={(valor) => {
                if (valor) field.onChange(valor);
              }}
              ariaInvalid={Boolean(errores.tipo)}
            />
          )}
        />
      </FormField>
      <TextField id="tipo-retencion-codigo" label="CÓDIGO SRI" required maxLength={10} error={errores.codigoSri?.message} {...register("codigoSri")} />
      <div className="sm:col-span-2">
        <TextField id="tipo-retencion-nombre" label="NOMBRE" required maxLength={255} error={errores.nombre?.message} {...register("nombre")} />
      </div>
      <FormField label="PORCENTAJE" htmlFor="tipo-retencion-porcentaje" required error={errores.porcentaje?.message}>
        <Controller
          control={control}
          name="porcentaje"
          render={({ field }) => (
            <MoneyInput
              id="tipo-retencion-porcentaje"
              value={field.value}
              onChange={field.onChange}
              onBlur={field.onBlur}
              ariaInvalid={Boolean(errores.porcentaje)}
            />
          )}
        />
      </FormField>
    </form>
  );
}
