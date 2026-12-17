"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { FormField } from "@/shared/components/form-field";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { Switch } from "@/shared/components/ui/switch";
import type { TipoCredito, TipoCreditoInput } from "@/modules/catalogos/domain/entities";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  nombre: z.string().trim().min(1, "El nombre es obligatorio").max(100, "Máximo 100 caracteres"),
  cuotas: z
    .string()
    .trim()
    .regex(/^\d+$/, "Ingrese un número entero")
    .refine((valor) => Number(valor) >= 1 && Number(valor) <= 360, "Entre 1 y 360 cuotas"),
  periodicidad: z.enum(["MENSUAL", "SEMANAL"]),
  orden: z
    .string()
    .trim()
    .regex(/^\d+$/, "Ingrese un número entero")
    .refine((valor) => Number(valor) >= 0 && Number(valor) <= 9999, "Entre 0 y 9999"),
  aplicaVenta: z.boolean(),
  aplicaCompra: z.boolean(),
});

type Valores = z.infer<typeof esquema>;

const OPCIONES_PERIODICIDAD = [
  { value: "MENSUAL" as const, label: "Mensual" },
  { value: "SEMANAL" as const, label: "Semanal" },
];

function valoresIniciales(registro: TipoCredito | null): Valores {
  return {
    nombre: registro?.nombre ?? "",
    cuotas: String(registro?.cuotas ?? 1),
    periodicidad: registro?.periodicidad ?? "MENSUAL",
    orden: String(registro?.orden ?? 0),
    aplicaVenta: registro?.aplicaVenta ?? true,
    aplicaCompra: registro?.aplicaCompra ?? true,
  };
}

export function TipoCreditoForm({ formId, registro, onSubmit }: FormularioCatalogoProps<TipoCredito, TipoCreditoInput>) {
  const { register, control, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciales(registro),
  });
  const errores = formState.errors;

  return (
    <form
      id={formId}
      noValidate
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={handleSubmit((valores) =>
        onSubmit({
          nombre: valores.nombre.trim(),
          cuotas: Number(valores.cuotas),
          periodicidad: valores.periodicidad,
          orden: Number(valores.orden),
          aplicaVenta: valores.aplicaVenta,
          aplicaCompra: valores.aplicaCompra,
        }),
      )}
    >
      <div className="sm:col-span-2">
        <TextField id="tipo-credito-nombre" label="Nombre" required maxLength={100} error={errores.nombre?.message} {...register("nombre")} />
      </div>
      <TextField id="tipo-credito-cuotas" label="Cuotas" required inputMode="numeric" error={errores.cuotas?.message} {...register("cuotas")} />
      <FormField label="Periodicidad" htmlFor="tipo-credito-periodicidad" required error={errores.periodicidad?.message}>
        <Controller
          control={control}
          name="periodicidad"
          render={({ field }) => (
            <SimpleSelect
              id="tipo-credito-periodicidad"
              options={OPCIONES_PERIODICIDAD}
              value={field.value}
              onChange={(valor) => {
                if (valor) field.onChange(valor);
              }}
              ariaInvalid={Boolean(errores.periodicidad)}
            />
          )}
        />
      </FormField>
      <TextField id="tipo-credito-orden" label="Orden" inputMode="numeric" error={errores.orden?.message} {...register("orden")} />
      <div className="flex flex-col gap-4">
        <FormField label="Aplica en venta" htmlFor="tipo-credito-venta">
          <Controller
            control={control}
            name="aplicaVenta"
            render={({ field }) => (
              <Switch id="tipo-credito-venta" checked={field.value} onCheckedChange={field.onChange} />
            )}
          />
        </FormField>
        <FormField label="Aplica en compra" htmlFor="tipo-credito-compra">
          <Controller
            control={control}
            name="aplicaCompra"
            render={({ field }) => (
              <Switch id="tipo-credito-compra" checked={field.value} onCheckedChange={field.onChange} />
            )}
          />
        </FormField>
      </div>
    </form>
  );
}
