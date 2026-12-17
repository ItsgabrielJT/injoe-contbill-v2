"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import type { GrupoProveedor, GrupoProveedorInput } from "@/modules/catalogos/domain/entities";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  nombre: z.string().trim().min(1, "El nombre es obligatorio").max(150, "Máximo 150 caracteres"),
  descripcion: z.string().trim().max(1000, "Máximo 1000 caracteres"),
});

type Valores = z.infer<typeof esquema>;

export function GrupoProveedorForm({ formId, registro, onSubmit }: FormularioCatalogoProps<GrupoProveedor, GrupoProveedorInput>) {
  const { register, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: { nombre: registro?.nombre ?? "", descripcion: registro?.descripcion ?? "" },
  });
  const errores = formState.errors;

  return (
    <form
      id={formId}
      noValidate
      className="grid gap-4"
      onSubmit={handleSubmit((valores) =>
        onSubmit({ nombre: valores.nombre, descripcion: valores.descripcion || null }),
      )}
    >
      <TextField id="grupo-proveedor-nombre" label="Nombre" required maxLength={150} error={errores.nombre?.message} {...register("nombre")} />
      <TextareaField id="grupo-proveedor-descripcion" label="Descripción" maxLength={1000} error={errores.descripcion?.message} {...register("descripcion")} />
    </form>
  );
}
