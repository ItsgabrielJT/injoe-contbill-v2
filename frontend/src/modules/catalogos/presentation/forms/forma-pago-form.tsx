"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { FormField } from "@/shared/components/form-field";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Switch } from "@/shared/components/ui/switch";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { FormaPago, FormaPagoInput } from "@/modules/catalogos/domain/entities";
import { listarFormasPagoSri } from "@/modules/catalogos/infrastructure/catalogos-api";
import { aMayusculas } from "@/shared/lib/formato";
import type { FormularioCatalogoProps } from "../components/catalogo-panel";

const esquema = z.object({
  codigo: z.string().trim().min(1, "El código es obligatorio").max(30, "Máximo 30 caracteres"),
  nombre: z.string().trim().min(1, "El nombre es obligatorio").max(100, "Máximo 100 caracteres"),
  descripcion: z.string().trim().max(250, "Máximo 250 caracteres"),
  formaPagoSriId: z.string().min(1, "Seleccione la forma de pago SRI"),
  aplicaVenta: z.boolean(),
  aplicaCompra: z.boolean(),
});

type Valores = z.infer<typeof esquema>;

/** Etiqueta "CODIGO - NOMBRE" del catálogo SRI, en mayúsculas. */
function etiquetaSri(codigo: string, nombre: string): string {
  return aMayusculas(`${codigo} - ${nombre}`) ?? "";
}

function valoresIniciales(registro: FormaPago | null): Valores {
  return {
    codigo: registro?.codigo ?? "",
    nombre: registro?.nombre ?? "",
    descripcion: registro?.descripcion ?? "",
    formaPagoSriId: registro?.formaPagoSriId != null ? String(registro.formaPagoSriId) : "",
    aplicaVenta: registro?.aplicaVenta ?? true,
    aplicaCompra: registro?.aplicaCompra ?? true,
  };
}

export function FormaPagoForm({ formId, registro, onSubmit }: FormularioCatalogoProps<FormaPago, FormaPagoInput>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const { register, control, handleSubmit, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciales(registro),
  });
  const errores = formState.errors;

  const opcionesSri = useQuery({
    queryKey: ["catalogos", "formas-pago-sri"],
    queryFn: () => listarFormasPagoSri(token),
    enabled: token !== "",
    staleTime: 5 * 60 * 1000,
  });

  const items: SimpleSelectOption<string>[] = (opcionesSri.data ?? []).map((opcion) => ({
    value: String(opcion.id),
    label: etiquetaSri(opcion.codigo, opcion.nombre),
  }));
  // Si la forma SRI guardada ya no está activa, se conserva en la lista para no perder el valor al editar.
  const sriGuardada = registro?.formaPagoSriId;
  if (sriGuardada != null && !items.some((item) => item.value === String(sriGuardada))) {
    items.unshift({
      value: String(sriGuardada),
      label: etiquetaSri(registro?.formaPagoSriCodigo ?? "", registro?.formaPagoSriNombre ?? ""),
    });
  }

  const esSistema = registro?.esSistema ?? false;

  return (
    <form
      id={formId}
      noValidate
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={handleSubmit((valores) =>
        onSubmit({
          codigo: valores.codigo.trim(),
          nombre: valores.nombre.trim(),
          descripcion: valores.descripcion || null,
          formaPagoSriId: Number(valores.formaPagoSriId),
          aplicaVenta: valores.aplicaVenta,
          aplicaCompra: valores.aplicaCompra,
        }),
      )}
    >
      <TextField
        id="forma-pago-codigo"
        label="Código"
        required
        maxLength={30}
        disabled={esSistema}
        error={errores.codigo?.message}
        {...register("codigo")}
      />
      <TextField id="forma-pago-nombre" label="Nombre" required maxLength={100} error={errores.nombre?.message} {...register("nombre")} />
      <div className="sm:col-span-2">
        <TextareaField id="forma-pago-descripcion" label="Descripción" maxLength={250} error={errores.descripcion?.message} {...register("descripcion")} />
      </div>
      <div className="sm:col-span-2">
        <FormField label="Forma de pago SRI" htmlFor="forma-pago-sri" required error={errores.formaPagoSriId?.message}>
          <Controller
            control={control}
            name="formaPagoSriId"
            render={({ field }) => (
              <SimpleSelect
                id="forma-pago-sri"
                options={items}
                value={field.value === "" ? null : field.value}
                placeholder="Seleccionar forma de pago SRI"
                disabled={esSistema}
                onChange={(valor) => field.onChange(valor ?? "")}
                ariaInvalid={Boolean(errores.formaPagoSriId)}
              />
            )}
          />
        </FormField>
      </div>
      <div className="flex flex-col gap-4">
        <FormField label="Aplica en venta" htmlFor="forma-pago-venta">
          <Controller
            control={control}
            name="aplicaVenta"
            render={({ field }) => (
              <Switch id="forma-pago-venta" checked={field.value} disabled={esSistema} onCheckedChange={field.onChange} />
            )}
          />
        </FormField>
      </div>
      <div className="flex flex-col gap-4">
        <FormField label="Aplica en compra" htmlFor="forma-pago-compra">
          <Controller
            control={control}
            name="aplicaCompra"
            render={({ field }) => (
              <Switch id="forma-pago-compra" checked={field.value} disabled={esSistema} onCheckedChange={field.onChange} />
            )}
          />
        </FormField>
      </div>
    </form>
  );
}
