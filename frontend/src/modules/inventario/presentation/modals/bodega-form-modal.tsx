"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle } from "lucide-react";
import { z } from "zod";
import type { Bodega } from "@/modules/inventario/domain/entities";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { TextField } from "@/shared/components/text-field";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Label } from "@/shared/components/ui/label";

const FORMULARIO_ID = "bodega-form";

const schema = z.object({
  nombre: z.string().trim().min(2, "El nombre es obligatorio").max(120),
  ubicacion: z.string().max(255),
  activo: z.boolean(),
});

export type BodegaFormValues = z.infer<typeof schema>;

interface Props {
  abierto: boolean;
  cargando?: boolean;
  bodega?: Bodega | null;
  onClose: () => void;
  onSubmit: (values: BodegaFormValues) => Promise<void>;
}

/** Modal de BODEGA para crear y editar. El guardado lo resuelve la página (onSubmit). */
export function BodegaFormModal({ abierto, cargando, bodega, onClose, onSubmit }: Props) {
  const form = useForm<BodegaFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { nombre: bodega?.nombre ?? "", ubicacion: bodega?.ubicacion ?? "", activo: bodega?.activo ?? true },
  });

  useEffect(() => {
    if (abierto) {
      form.reset({
        nombre: bodega?.nombre ?? "",
        ubicacion: bodega?.ubicacion ?? "",
        activo: bodega?.activo ?? true,
      });
    }
  }, [abierto, bodega, form]);

  const errores = form.formState.errors;

  return (
    <AppModal
      open={abierto}
      onOpenChange={(abriendo) => {
        if (!abriendo) onClose();
      }}
      size="xl"
      title={bodega ? "Editar bodega" : "Nueva bodega"}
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
        <TextField id="bodega-nombre" label="Nombre" required maxLength={120} error={errores.nombre?.message} {...form.register("nombre")} />
        <TextField id="bodega-ubicacion" label="Ubicación" maxLength={255} error={errores.ubicacion?.message} {...form.register("ubicacion")} />
        <div className="flex items-center gap-2">
          <Checkbox id="bodega-activa" checked={form.watch("activo")} onCheckedChange={(valor) => form.setValue("activo", valor, { shouldDirty: true })} />
          <Label htmlFor="bodega-activa">Bodega activa</Label>
        </div>
      </form>
    </AppModal>
  );
}
