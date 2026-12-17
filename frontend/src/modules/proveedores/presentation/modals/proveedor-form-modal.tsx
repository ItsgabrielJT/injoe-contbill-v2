"use client";

import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import type { Proveedor, TipoPersona } from "@/modules/proveedores/domain/entities";
import { TIPO_PERSONA_OPCIONES, inferIdentificationType } from "@/modules/proveedores/domain/labels";
import {
  identificationValidationMessage,
  isValidEmail,
  isValidIdentificationByType,
  isValidSupplierPhone,
} from "@/modules/proveedores/domain/validators";
import { RetencionesMultiSelect, MAX_RETENCIONES_PROVEEDOR } from "@/modules/proveedores/presentation/components/retenciones-multi-select";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { FormField } from "@/shared/components/form-field";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { UbicacionSelects, type UbicacionSelectsValue } from "@/shared/components/ubicacion-selects";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Label } from "@/shared/components/ui/label";

const FORM_ID = "formulario-proveedor";

const schema = z
  .object({
    identificacion: z.string().trim().regex(/^\d{10}$|^\d{13}$/, "RUC (13) o cédula (10) dígitos"),
    nombres: z.string().trim().min(2, "El nombre es obligatorio").max(255),
    tipo_persona: z.enum(["PERSONA_NATURAL", "PERSONA_JURIDICA"]),
    razon_social: z.string().max(255),
    direccion: z.string().max(500, "Máximo 500 caracteres"),
    telefono: z
      .string()
      .refine((valor) => isValidSupplierPhone(valor), "Teléfono inválido (ej. 0987654321 o 7 a 15 dígitos)"),
    correo: z
      .string()
      .trim()
      .refine((valor) => valor === "" || isValidEmail(valor), "Correo electrónico inválido"),
    provincia_codigo: z.string().nullable(),
    canton_codigo: z.string().nullable(),
    parroquia_codigo: z.string().nullable(),
    tipos_retencion_ids: z.array(z.number()).max(MAX_RETENCIONES_PROVEEDOR, `Máximo ${MAX_RETENCIONES_PROVEEDOR} retenciones`),
    notas: z.string(),
    activo: z.boolean(),
    grupo_proveedor_id: z.number().nullable(),
  })
  .superRefine((valores, ctx) => {
    if (/^\d{10}$|^\d{13}$/.test(valores.identificacion)) {
      const tipo = inferIdentificationType(valores.identificacion);
      if (!isValidIdentificationByType(tipo, valores.identificacion)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["identificacion"],
          message: identificationValidationMessage(tipo),
        });
      }
    }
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
  const ubicacion: UbicacionSelectsValue = {
    provinciaCodigo: form.watch("provincia_codigo"),
    cantonCodigo: form.watch("canton_codigo"),
    parroquiaCodigo: form.watch("parroquia_codigo"),
  };

  useEffect(() => {
    if (abierto) form.reset(valores(proveedor));
  }, [abierto, proveedor, form]);

  function cambiarUbicacion(patch: Partial<UbicacionSelectsValue>) {
    if (patch.provinciaCodigo !== undefined) {
      form.setValue("provincia_codigo", patch.provinciaCodigo, { shouldDirty: true });
    }
    if (patch.cantonCodigo !== undefined) {
      form.setValue("canton_codigo", patch.cantonCodigo, { shouldDirty: true });
    }
    if (patch.parroquiaCodigo !== undefined) {
      form.setValue("parroquia_codigo", patch.parroquiaCodigo, { shouldDirty: true });
    }
  }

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
                options={TIPO_PERSONA_OPCIONES}
                value={field.value}
                onChange={(valor) => {
                  if (valor) field.onChange(valor);
                }}
              />
            )}
          />
        </FormField>
        <TextField
          id="proveedor-razon-social"
          label="Razón social"
          maxLength={255}
          error={errores.razon_social?.message}
          {...form.register("razon_social")}
        />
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
        <TextField
          id="proveedor-telefono"
          label="Teléfono"
          uppercase={false}
          maxLength={20}
          error={errores.telefono?.message}
          {...form.register("telefono")}
        />
        <TextField
          id="proveedor-correo"
          label="Correo"
          type="email"
          error={errores.correo?.message}
          {...form.register("correo")}
        />
        <TextField
          id="proveedor-direccion"
          label="Dirección"
          containerClassName="sm:col-span-2"
          maxLength={500}
          error={errores.direccion?.message}
          {...form.register("direccion")}
        />

        <div className="flex flex-col gap-3 sm:col-span-2">
          <p className="text-sm font-medium text-foreground">Ubicación</p>
          <UbicacionSelects value={ubicacion} onChange={cambiarUbicacion} idPrefix="proveedor-ubicacion" />
        </div>

        <FormField
          label="Retenciones"
          htmlFor="proveedor-retenciones"
          className="sm:col-span-2"
          error={errores.tipos_retencion_ids?.message}
        >
          <Controller
            control={form.control}
            name="tipos_retencion_ids"
            render={({ field }) => (
              <RetencionesMultiSelect
                id="proveedor-retenciones"
                value={field.value}
                initialItems={proveedor?.tiposRetencion ?? []}
                onChange={field.onChange}
                ariaInvalid={Boolean(errores.tipos_retencion_ids)}
              />
            )}
          />
        </FormField>

        <TextareaField
          id="proveedor-notas"
          label="Notas"
          containerClassName="sm:col-span-2"
          {...form.register("notas")}
        />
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
    provincia_codigo: proveedor?.provinciaCodigo ?? null,
    canton_codigo: proveedor?.cantonCodigo ?? null,
    parroquia_codigo: proveedor?.parroquiaCodigo ?? null,
    tipos_retencion_ids: proveedor?.tiposRetencion.map((item) => item.id) ?? [],
    notas: proveedor?.notas ?? "",
    activo: proveedor?.activo ?? true,
    grupo_proveedor_id: proveedor?.grupoProveedorId ?? null,
  };
}
