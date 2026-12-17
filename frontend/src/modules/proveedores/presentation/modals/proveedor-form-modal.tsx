"use client";

import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import type { Proveedor, TipoPersona } from "@/modules/proveedores/domain/entities";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { FormField } from "@/shared/components/form-field";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Label } from "@/shared/components/ui/label";

const FORM_ID = "formulario-proveedor";

const OPCIONES_TIPO: SimpleSelectOption<TipoPersona>[] = [
  { value: "PERSONA_NATURAL", label: "Persona natural" },
  { value: "PERSONA_JURIDICA", label: "Persona jurídica" },
];

const schema = z.object({
  identificacion: z.string().regex(/^\d{10}$|^\d{13}$/, "RUC (13) o cédula (10) dígitos"),
  nombres: z.string().trim().min(2, "El nombre es obligatorio").max(255),
  tipo_persona: z.enum(["PERSONA_NATURAL", "PERSONA_JURIDICA"]),
  razon_social: z.string().max(255),
  direccion: z.string(),
  telefono: z.string(),
  correo: z.string(),
  direccion_fiscal: z.string(),
  telefono_fiscal: z.string(),
  correo_fiscal: z.string(),
  notas: z.string(),
  activo: z.boolean(),
  grupo_proveedor_id: z.number().nullable(),
});

export type ProveedorFormValues = z.infer<typeof schema>;

interface Props {
  abierto: boolean;
  cargando?: boolean;
  proveedor?: Proveedor | null;
  grupos: SimpleSelectOption<number>[];
  onClose: () => void;
  onSubmit: (values: ProveedorFormValues) => Promise<void>;
}

/** Modal para crear y editar un proveedor. La lógica de guardado vive en la página. */
export function ProveedorFormModal({ abierto, cargando, proveedor, grupos, onClose, onSubmit }: Readonly<Props>) {
  const form = useForm<ProveedorFormValues>({
    resolver: zodResolver(schema),
    defaultValues: valores(proveedor),
  });
  const errores = form.formState.errors;

  useEffect(() => {
    if (abierto) form.reset(valores(proveedor));
  }, [abierto, proveedor, form]);

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onClose();
      }}
      title={proveedor ? "Editar proveedor" : "Nuevo proveedor"}
      description="Solo son obligatorios el RUC/cédula y el nombre."
      size="xl"
      footer={
        <>
          <AppButton variant="outline" onClick={onClose} disabled={cargando}>
            Cancelar
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={cargando}>
            Guardar
          </AppButton>
        </>
      }
    >
      <form id={FORM_ID} noValidate className="grid gap-4 sm:grid-cols-2" onSubmit={form.handleSubmit(onSubmit)}>
        <TextField
          id="proveedor-identificacion"
          label="RUC / Cédula"
          required
          maxLength={13}
          error={errores.identificacion?.message}
          {...form.register("identificacion")}
        />
        <TextField
          id="proveedor-nombres"
          label="Nombre"
          required
          maxLength={255}
          error={errores.nombres?.message}
          {...form.register("nombres")}
        />
        <FormField label="Tipo de persona" htmlFor="proveedor-tipo">
          <Controller
            control={form.control}
            name="tipo_persona"
            render={({ field }) => (
              <SimpleSelect
                id="proveedor-tipo"
                options={OPCIONES_TIPO}
                value={field.value}
                onChange={(valor) => {
                  if (valor) field.onChange(valor);
                }}
              />
            )}
          />
        </FormField>
        <TextField id="proveedor-razon-social" label="Razón social" maxLength={255} error={errores.razon_social?.message} {...form.register("razon_social")} />
        <FormField label="Grupo de proveedor" htmlFor="proveedor-grupo">
          <Controller
            control={form.control}
            name="grupo_proveedor_id"
            render={({ field }) => (
              <SimpleSelect
                id="proveedor-grupo"
                options={grupos}
                value={field.value}
                onChange={(valor) => field.onChange(valor)}
                placeholder="Sin grupo"
                clearable
              />
            )}
          />
        </FormField>
        <TextField id="proveedor-telefono" label="Teléfono" {...form.register("telefono")} />
        <TextField id="proveedor-correo" label="Correo" type="email" {...form.register("correo")} />
        <TextField id="proveedor-direccion" label="Dirección" containerClassName="sm:col-span-2" {...form.register("direccion")} />
        <TextField id="proveedor-telefono-fiscal" label="Teléfono fiscal" {...form.register("telefono_fiscal")} />
        <TextField id="proveedor-correo-fiscal" label="Correo fiscal" type="email" {...form.register("correo_fiscal")} />
        <TextField
          id="proveedor-direccion-fiscal"
          label="Dirección fiscal"
          containerClassName="sm:col-span-2"
          {...form.register("direccion_fiscal")}
        />
        <TextareaField id="proveedor-notas" label="Notas" containerClassName="sm:col-span-2" {...form.register("notas")} />
        <div className="flex items-center gap-2 sm:col-span-2">
          <Controller
            control={form.control}
            name="activo"
            render={({ field }) => (
              <Checkbox
                id="proveedor-activo"
                checked={field.value}
                onCheckedChange={(valor: boolean) => field.onChange(valor)}
              />
            )}
          />
          <Label htmlFor="proveedor-activo">Activo</Label>
        </div>
      </form>
    </AppModal>
  );
}

function valores(proveedor?: Proveedor | null): ProveedorFormValues {
  return {
    identificacion: proveedor?.identificacion ?? "",
    nombres: proveedor?.nombres ?? "",
    tipo_persona: (proveedor?.tipoPersona ?? "PERSONA_NATURAL") as TipoPersona,
    razon_social: proveedor?.razonSocial ?? "",
    direccion: proveedor?.direccion ?? "",
    telefono: proveedor?.telefono ?? "",
    correo: proveedor?.correo ?? "",
    direccion_fiscal: proveedor?.direccionFiscal ?? "",
    telefono_fiscal: proveedor?.telefonoFiscal ?? "",
    correo_fiscal: proveedor?.correoFiscal ?? "",
    notas: proveedor?.notas ?? "",
    activo: proveedor?.activo ?? true,
    grupo_proveedor_id: proveedor?.grupoProveedorId ?? null,
  };
}
