"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import type { Banco, CuentaBancaria, CuentaBancariaInput } from "@/modules/catalogos/domain/entities";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  bancoId: z.number({ required_error: "El banco es obligatorio" }).int().positive("El banco es obligatorio"),
  numeroCuenta: z.string().trim().min(1, "El número de cuenta es obligatorio").max(50, "Máximo 50 caracteres"),
  tipo: z.enum(["AHORROS", "CORRIENTE"]),
  saldo: z
    .string()
    .refine((valor) => valor === "" || /^-?\d+(\.\d{1,2})?$/.test(valor), "Monto inválido"),
});

type Valores = z.infer<typeof esquema>;

const OPCIONES_TIPO = [
  { value: "AHORROS" as const, label: "Ahorros" },
  { value: "CORRIENTE" as const, label: "Corriente" },
];

interface Props extends FormularioCatalogoProps<CuentaBancaria, CuentaBancariaInput> {
  bancos: Banco[];
}

export function CuentaBancariaForm({ formId, registro, bancos, onSubmit }: Readonly<Props>) {
  const { register, control, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: {
      bancoId: registro?.bancoId ?? 0,
      numeroCuenta: registro?.numeroCuenta ?? "",
      tipo: registro?.tipo ?? "AHORROS",
      saldo: registro ? String(registro.saldo) : "",
    },
  });
  const errores = formState.errors;
  // Solo bancos activos, más el banco actual de la cuenta aunque esté inactivo.
  const opcionesBanco = bancos
    .filter((banco) => banco.activo || banco.id === registro?.bancoId)
    .map((banco) => ({ value: banco.id, label: banco.nombre }));

  return (
    <form
      id={formId}
      noValidate
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={handleSubmit((valores) =>
        onSubmit({
          bancoId: valores.bancoId,
          numeroCuenta: valores.numeroCuenta,
          tipo: valores.tipo,
          saldo: Number(valores.saldo || 0),
        }),
      )}
    >
      <FormField label="Banco" htmlFor="cuenta-bancaria-banco" required error={errores.bancoId?.message}>
        <Controller
          control={control}
          name="bancoId"
          render={({ field }) => (
            <SimpleSelect
              id="cuenta-bancaria-banco"
              options={opcionesBanco}
              value={field.value || null}
              onChange={(valor) => field.onChange(valor ?? 0)}
              placeholder="Seleccionar banco"
              ariaInvalid={Boolean(errores.bancoId)}
            />
          )}
        />
      </FormField>
      <TextField id="cuenta-bancaria-numero" label="Número de cuenta" required maxLength={50} error={errores.numeroCuenta?.message} {...register("numeroCuenta")} />
      <FormField label="Tipo" htmlFor="cuenta-bancaria-tipo" required error={errores.tipo?.message}>
        <Controller
          control={control}
          name="tipo"
          render={({ field }) => (
            <SimpleSelect
              id="cuenta-bancaria-tipo"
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
      <FormField label="Saldo" htmlFor="cuenta-bancaria-saldo" error={errores.saldo?.message}>
        <Controller
          control={control}
          name="saldo"
          render={({ field }) => (
            <MoneyInput
              id="cuenta-bancaria-saldo"
              value={field.value}
              onChange={field.onChange}
              onBlur={field.onBlur}
              allowNegative
              ariaInvalid={Boolean(errores.saldo)}
            />
          )}
        />
      </FormField>
    </form>
  );
}
