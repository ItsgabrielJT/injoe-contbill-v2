"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { TextField } from "@/shared/components/text-field";
import type { Banco, BancoInput } from "@/modules/catalogos/domain/entities";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  nombre: z.string().trim().min(1, "EL NOMBRE ES OBLIGATORIO").max(150, "MÁXIMO 150 CARACTERES"),
});

type Valores = z.infer<typeof esquema>;

export function BancoForm({ formId, registro, onSubmit }: FormularioCatalogoProps<Banco, BancoInput>) {
  const { register, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: { nombre: registro?.nombre ?? "" },
  });

  return (
    <form id={formId} noValidate className="grid gap-4" onSubmit={handleSubmit((valores) => onSubmit({ nombre: valores.nombre }))}>
      <TextField id="banco-nombre" label="NOMBRE" required maxLength={150} error={formState.errors.nombre?.message} {...register("nombre")} />
    </form>
  );
}
