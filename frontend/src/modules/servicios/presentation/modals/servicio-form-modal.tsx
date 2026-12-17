"use client";

import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Wand2 } from "lucide-react";
import { toast } from "sonner";
import { z } from "zod";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import {
  CATEGORIAS_SERVICIO,
  TIPOS_IMPUESTO,
  generarCodigoServicio,
  type CategoriaServicio,
  type Servicio,
  type ServicioInput,
  type TipoImpuesto,
} from "@/modules/servicios/domain/entities";
import { SERVICIOS_KEY } from "@/modules/servicios/domain/query-keys";
import { actualizarServicio, crearServicio } from "@/modules/servicios/infrastructure/servicios-api";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { NumberField } from "@/shared/components/number-field";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Label } from "@/shared/components/ui/label";
import { Switch } from "@/shared/components/ui/switch";
import { isApiError } from "@/shared/infrastructure/http/http-error";

const FORM_ID = "formulario-servicio";
const DESCRIPCION_MAX = 500;

const schema = z.object({
  codigo: z.string().max(20, "El código no puede superar 20 caracteres"),
  nombre: z
    .string()
    .trim()
    .min(2, "El nombre del servicio es obligatorio")
    .max(255, "El nombre no puede superar 255 caracteres"),
  descripcion: z.string().max(DESCRIPCION_MAX, `La descripción no puede superar ${DESCRIPCION_MAX} caracteres`),
  categoria: z.string(),
  precio_venta: z.coerce
    .number({ invalid_type_error: "El precio de venta es obligatorio" })
    .gt(0, "El precio de venta debe ser mayor a 0")
    .lte(99999999.99, "El precio supera el máximo permitido"),
  aplica_iva: z.boolean(),
  tipo_impuesto: z
    .string()
    .min(1, "El tipo de impuesto es obligatorio")
    .refine(
      (valor): valor is "0" | "5" | "15" | "no_objeto" | "exento_iva" =>
        ["0", "5", "15", "no_objeto", "exento_iva"].includes(valor),
      "Selecciona un tipo de impuesto válido",
    ),
  peso: z.preprocess((valor) => {
    if (valor === "" || valor === undefined || valor === null) {
      return undefined;
    }
    const numero = Number(valor);
    return Number.isNaN(numero) ? valor : numero;
  }, z.number({ invalid_type_error: "El peso debe ser un número" }).min(0, "El peso no puede ser negativo").optional()),
  activo: z.boolean(),
});

export type ServicioFormValues = z.output<typeof schema>;
type ServicioFormInput = z.input<typeof schema>;

const OPCIONES_CATEGORIA: SimpleSelectOption<string>[] = CATEGORIAS_SERVICIO.map((item) => ({
  value: item.value,
  label: item.label,
}));

const OPCIONES_IMPUESTO: SimpleSelectOption<string>[] = TIPOS_IMPUESTO.map((item) => ({
  value: item.value,
  label: item.label,
}));

function valoresIniciales(servicio?: Servicio | null): ServicioFormInput {
  return {
    codigo: servicio?.codigo ?? generarCodigoServicio(),
    nombre: servicio?.nombre ?? "",
    descripcion: servicio?.descripcion ?? "",
    categoria: servicio?.categoria ?? "",
    precio_venta: servicio?.precioVenta ?? ("" as unknown as number),
    aplica_iva: servicio?.aplicaIva ?? true,
    tipo_impuesto: (servicio?.tipoImpuesto ?? "") as TipoImpuesto,
    peso: servicio?.peso ?? undefined,
    activo: servicio?.activo ?? true,
  };
}

function aCategoria(valor: string): CategoriaServicio | null {
  return CATEGORIAS_SERVICIO.find((item) => item.value === valor)?.value ?? null;
}

function aInput(values: ServicioFormValues): ServicioInput {
  return {
    nombre: values.nombre,
    precio_venta: Number(values.precio_venta),
    tipo_impuesto: values.tipo_impuesto,
    codigo: values.codigo.trim() || null,
    descripcion: values.descripcion.trim() || null,
    categoria: aCategoria(values.categoria),
    aplica_iva: values.aplica_iva,
    peso: values.peso ?? null,
    activo: values.activo,
  };
}

function recolectarMensajes(error: unknown): string[] {
  const mensajes: string[] = [];
  const visitar = (nodo: unknown) => {
    if (!nodo || typeof nodo !== "object") {
      return;
    }
    const rec = nodo as Record<string, unknown>;
    if (typeof rec.message === "string" && rec.message.trim()) {
      mensajes.push(rec.message);
    }
    for (const [clave, valor] of Object.entries(rec)) {
      if (clave === "ref" || clave === "type" || clave === "types") {
        continue;
      }
      visitar(valor);
    }
  };
  visitar(error);
  return [...new Set(mensajes)];
}

interface ServicioFormModalProps {
  abierto: boolean;
  /** Servicio a editar; null para crear. */
  servicio: Servicio | null;
  onCerrar: () => void;
}

/** Modal para crear o editar un servicio. Guarda con React Query y refresca el listado al terminar. */
export function ServicioFormModal({ abierto, servicio, onCerrar }: Readonly<ServicioFormModalProps>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const form = useForm<ServicioFormInput, unknown, ServicioFormValues>({
    resolver: zodResolver(schema),
    defaultValues: valoresIniciales(servicio),
    mode: "onSubmit",
    reValidateMode: "onChange",
  });
  const mensajesError = recolectarMensajes(form.formState.errors);
  const descripcion = form.watch("descripcion") ?? "";

  useEffect(() => {
    if (abierto) {
      form.reset(valoresIniciales(servicio));
    }
  }, [abierto, servicio, form]);

  const guardar = useMutation({
    mutationFn: (values: ServicioFormValues) => {
      const body = aInput(values);
      return servicio ? actualizarServicio(token, servicio.id, body) : crearServicio(token, body);
    },
    onSuccess: () => {
      toast.success(servicio ? "Servicio actualizado" : "Servicio registrado");
      void queryClient.invalidateQueries({ queryKey: [SERVICIOS_KEY] });
      onCerrar();
    },
    onError: (error) => {
      toast.error(isApiError(error) ? error.message : "No se pudo guardar el servicio");
    },
  });

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente && !guardar.isPending) onCerrar();
      }}
      title={servicio ? "Editar servicio" : "Nuevo servicio"}
      description="Solo nombre, precio de venta y tipo de impuesto son obligatorios."
      size="xl"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onCerrar} disabled={guardar.isPending}>
            Cancelar
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={guardar.isPending}>
            Guardar
          </AppButton>
        </>
      }
    >
      <form
        id={FORM_ID}
        noValidate
        className="flex flex-col gap-8"
        onSubmit={form.handleSubmit(
          (values) => guardar.mutate(values),
          () => {
            requestAnimationFrame(() => {
              document.getElementById("servicio-form-errores")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            });
          },
        )}
      >
        {form.formState.isSubmitted && mensajesError.length > 0 ? (
          <div id="servicio-form-errores">
            <InfoPanel title="No se pudo guardar. Revisa estos campos:" tone="warning">
              <ul className="list-disc space-y-0.5 pl-5">
                {mensajesError.map((mensaje) => (
                  <li key={mensaje}>{mensaje}</li>
                ))}
              </ul>
            </InfoPanel>
          </div>
        ) : null}

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Información principal</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <TextField
                id="servicio-nombre"
                label="Nombre del servicio"
                required
                maxLength={255}
                placeholder="Cambio de aceite"
                error={form.formState.errors.nombre?.message}
                {...form.register("nombre")}
              />
            </div>
            <div className="flex items-end gap-2 sm:col-span-2">
              <TextField
                id="servicio-codigo"
                label="Código"
                maxLength={20}
                placeholder="Lrct-00212"
                containerClassName="min-w-0 flex-1"
                error={form.formState.errors.codigo?.message}
                {...form.register("codigo")}
              />
              <AppButton
                type="button"
                variant="outline"
                leftIcon={<Wand2 className="h-4 w-4" />}
                onClick={() => form.setValue("codigo", generarCodigoServicio(), { shouldValidate: true })}
              >
                Generar
              </AppButton>
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="servicio-categoria">Categoría</Label>
              <Controller
                control={form.control}
                name="categoria"
                render={({ field }) => (
                  <SimpleSelect
                    id="servicio-categoria"
                    options={OPCIONES_CATEGORIA}
                    value={field.value || null}
                    placeholder="Sin categoría"
                    clearable
                    onChange={(valor) => field.onChange(valor ?? "")}
                  />
                )}
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="servicio-impuesto">Tipo de impuesto *</Label>
              <Controller
                control={form.control}
                name="tipo_impuesto"
                render={({ field }) => (
                  <SimpleSelect
                    id="servicio-impuesto"
                    options={OPCIONES_IMPUESTO}
                    value={field.value || null}
                    placeholder="Selecciona"
                    ariaInvalid={Boolean(form.formState.errors.tipo_impuesto)}
                    onChange={(valor) => field.onChange(valor ?? "")}
                  />
                )}
              />
              {form.formState.errors.tipo_impuesto ? (
                <p className="text-xs text-destructive">{form.formState.errors.tipo_impuesto.message}</p>
              ) : null}
            </div>
            <div className="sm:col-span-2">
              <TextareaField
                id="servicio-descripcion"
                label="Descripción"
                maxLength={DESCRIPCION_MAX}
                rows={3}
                hint={`${descripcion.length}/${DESCRIPCION_MAX}`}
                error={form.formState.errors.descripcion?.message}
                {...form.register("descripcion")}
              />
            </div>
          </div>
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Precio</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <NumberField
              id="servicio-precio"
              label="Precio de venta (USD)"
              required
              step="0.01"
              min="0.01"
              placeholder="0.00"
              error={form.formState.errors.precio_venta?.message}
              {...form.register("precio_venta")}
            />
            <NumberField
              id="servicio-peso"
              label="Peso"
              step="0.01"
              min="0"
              placeholder="Opcional"
              error={form.formState.errors.peso?.message}
              {...form.register("peso")}
            />
          </div>
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Impuesto y estado</h3>
          <div className="flex items-center gap-3">
            <Controller
              control={form.control}
              name="aplica_iva"
              render={({ field }) => (
                <Switch id="servicio-aplica-iva" checked={field.value} onCheckedChange={(valor) => field.onChange(valor)} />
              )}
            />
            <Label htmlFor="servicio-aplica-iva">Aplica IVA</Label>
          </div>
          <div className="flex items-center gap-3">
            <Controller
              control={form.control}
              name="activo"
              render={({ field }) => (
                <Switch id="servicio-activo" checked={field.value} onCheckedChange={(valor) => field.onChange(valor)} />
              )}
            />
            <Label htmlFor="servicio-activo">Servicio activo</Label>
          </div>
        </section>
      </form>
    </AppModal>
  );
}
