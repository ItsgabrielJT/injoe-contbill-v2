"use client";

import { Controller, type UseFormReturn } from "react-hook-form";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { fieldControlClass } from "@/shared/components/field-styles";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Input } from "@/shared/components/ui/input";
import type { OpcionCatalogo, ProveedorOpcion } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import { NUMERO_DOCUMENTO_MAX, type CompraFormValues } from "./form-values";

export interface CompraHeaderFieldsProps {
  form: UseFormReturn<CompraFormValues>;
  /** Dirección del proveedor elegido (solo lectura). */
  direccionProveedor: string;
  tiposCredito: OpcionCatalogo[];
  sustentos: OpcionCatalogo[];
  bodegas: OpcionCatalogo[];
  formasPago: OpcionCatalogo[];
  /** Proveedor elegido en el buscador: el modal precarga su dirección y retenciones. */
  onProveedorElegido: (proveedor: ProveedorOpcion) => void;
}

function opciones(lista: OpcionCatalogo[]) {
  return lista.map((item) => ({ value: item.id, label: item.nombre }));
}

/** Cabecera del borrador: proveedor, fechas, tipo de compra, documento, autorización, crédito, forma de pago, bodega y descripción. */
export function CompraHeaderFields({
  form,
  direccionProveedor,
  tiposCredito,
  sustentos,
  bodegas,
  formasPago,
  onProveedorElegido,
}: Readonly<CompraHeaderFieldsProps>) {
  const { register, control, setValue, watch, formState } = form;
  const { errors } = formState;
  const proveedorId = watch("proveedorId");
  const proveedorNombre = watch("proveedorNombre");

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <FormField label="Proveedor" htmlFor="compra-proveedor" required error={errors.proveedorId?.message}>
        <AsyncSelect<ProveedorOpcion>
          id="compra-proveedor"
          value={proveedorId}
          selectedLabel={proveedorNombre || null}
          uppercase
          fetcher={(search) => comprasApi.buscarProveedores(search)}
          getValue={(proveedor) => proveedor.id}
          getLabel={(proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`}
          queryKey={[COMPRAS_KEY, "proveedores-formulario"]}
          placeholder="Buscar proveedor (3+ caracteres)…"
          ariaInvalid={Boolean(errors.proveedorId)}
          onChange={(proveedor) => {
            if (!proveedor) {
              setValue("proveedorId", null, { shouldValidate: true, shouldDirty: true });
              setValue("proveedorNombre", "");
              return;
            }
            setValue("proveedorId", proveedor.id, { shouldValidate: true, shouldDirty: true });
            setValue("proveedorNombre", proveedor.nombre);
            onProveedorElegido(proveedor);
          }}
        />
      </FormField>

      <FormField label="Dirección" htmlFor="compra-direccion">
        <Input id="compra-direccion" readOnly disabled value={direccionProveedor} placeholder="—" className={fieldControlClass} />
      </FormField>

      <TextField id="compra-emision" type="date" label="Fecha emisión" required error={errors.fechaEmision?.message} {...register("fechaEmision")} />

      <TextField id="compra-vencimiento" type="date" label="Fecha vencimiento" error={errors.fechaVencimiento?.message} {...register("fechaVencimiento")} />

      <TextField id="compra-pago" type="date" label="Fecha de pago" {...register("fechaPago")} />

      <FormField label="Tipo compra" htmlFor="compra-sustento">
        <Controller
          control={control}
          name="sustentoTributarioId"
          render={({ field }) => (
            <SimpleSelect<number>
              id="compra-sustento"
              options={opciones(sustentos)}
              value={field.value}
              placeholder="Seleccionar sustento"
              clearable
              onChange={field.onChange}
            />
          )}
        />
      </FormField>

      <TextField
        id="compra-num-documento"
        label="Núm. documento"
        required
        placeholder="001-001-344"
        maxLength={NUMERO_DOCUMENTO_MAX}
        error={errors.numeroDocumento?.message}
        {...register("numeroDocumento")}
      />

      <TextField
        id="compra-num-autorizacion"
        label="Núm. autorización"
        maxLength={60}
        placeholder="Hasta 49 dígitos del SRI…"
        error={errors.numeroAutorizacion?.message}
        {...register("numeroAutorizacion")}
      />

      <FormField label="Tipo crédito" htmlFor="compra-credito">
        <Controller
          control={control}
          name="tipoCreditoId"
          render={({ field }) => (
            <SimpleSelect<number>
              id="compra-credito"
              options={opciones(tiposCredito)}
              value={field.value}
              placeholder="Contado"
              clearable
              onChange={field.onChange}
            />
          )}
        />
      </FormField>

      <FormField label="Forma de pago" htmlFor="compra-forma-pago">
        <Controller
          control={control}
          name="formaPagoId"
          render={({ field }) => (
            <SimpleSelect<number>
              id="compra-forma-pago"
              options={opciones(formasPago)}
              value={field.value}
              placeholder="Seleccionar forma de pago"
              clearable
              onChange={field.onChange}
            />
          )}
        />
      </FormField>

      <FormField label="Bodega" htmlFor="compra-bodega">
        <Controller
          control={control}
          name="bodegaId"
          render={({ field }) => (
            <SimpleSelect<number>
              id="compra-bodega"
              options={opciones(bodegas)}
              value={field.value}
              placeholder="Seleccionar bodega"
              clearable
              onChange={field.onChange}
            />
          )}
        />
      </FormField>

      <div className="md:col-span-2 xl:col-span-3">
        <TextareaField id="compra-terminos" label="Términos" rows={2} uppercase maxLength={1000} error={errors.terminos?.message} {...register("terminos")} />
      </div>

      <div className="md:col-span-2 xl:col-span-3">
        <TextareaField id="compra-descripcion" label="Descripción" rows={2} uppercase maxLength={1000} error={errors.notas?.message} {...register("notas")} />
      </div>
    </div>
  );
}
