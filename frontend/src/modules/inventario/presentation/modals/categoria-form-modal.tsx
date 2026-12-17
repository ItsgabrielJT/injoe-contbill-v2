"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle } from "lucide-react";
import { z } from "zod";
import type { CategoriaProducto } from "@/modules/inventario/domain/entities";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Label } from "@/shared/components/ui/label";

const FORMULARIO_ID = "categoria-form";

const schema = z.object({
  nombre: z.string().trim().min(2, "El nombre es obligatorio").max(120, "Máximo 120 caracteres"),
  descripcion: z.string().max(500, "Máximo 500 caracteres"),
  activo: z.boolean(),
});

export type CategoriaFormValues = z.infer<typeof schema>;

interface Props {
  abierto: boolean;
  cargando?: boolean;
  categoria?: CategoriaProducto | null;
  onClose: () => void;
  onSubmit: (values: CategoriaFormValues) => Promise<void>;
}

/** Modal de CATEGORÍA para crear y editar. El guardado lo resuelve la página (onSubmit). */
export function CategoriaFormModal({ abierto, cargando, categoria, onClose, onSubmit }: Props) {
  const form = useForm<CategoriaFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { nombre: categoria?.nombre ?? "", descripcion: categoria?.descripcion ?? "", activo: categoria?.activo ?? true },
  });

  useEffect(() => {
    if (abierto) {
      form.reset({
        nombre: categoria?.nombre ?? "",
        descripcion: categoria?.descripcion ?? "",
        activo: categoria?.activo ?? true,
      });
    }
  }, [abierto, categoria, form]);

  const errores = form.formState.errors;

  return (
    <AppModal
      open={abierto}
      onOpenChange={(abriendo) => {
        if (!abriendo) onClose();
      }}
      size="xl"
      title={categoria ? "Editar categoría" : "Nueva categoría"}
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onClose}>Cancelar</AppButton>
          <AppButton type="submit" form={FORMULARIO_ID} loading={cargando} className="ml-auto">Guardar</AppButton>
        </>
      }
    >
      <form id={FORMULARIO_ID} className="space-y-4" onSubmit={form.handleSubmit(onSubmit)}>
        {form.formState.isSubmitted && Object.keys(errores).length > 0 && (
          <div className="flex gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
            <AlertCircle className="mt-0.5 h-4 w-4" aria-hidden="true" /> Revisa los campos obligatorios
          </div>
        )}
        <TextField id="categoria-nombre" label="Nombre" required maxLength={120} error={errores.nombre?.message} {...form.register("nombre")} />
        <TextareaField id="categoria-descripcion" label="Descripción" maxLength={500} error={errores.descripcion?.message} {...form.register("descripcion")} />
        <div className="flex items-center gap-2">
          <Checkbox id="categoria-activa" checked={form.watch("activo")} onCheckedChange={(valor) => form.setValue("activo", valor, { shouldDirty: true })} />
          <Label htmlFor="categoria-activa">Categoría activa</Label>
        </div>
      </form>
    </AppModal>
  );
}
