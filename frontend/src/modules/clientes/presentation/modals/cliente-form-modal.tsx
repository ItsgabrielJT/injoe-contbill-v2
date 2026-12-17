"use client";

import { useEffect } from "react";
import { Controller, useFieldArray, useForm, type UseFormRegister } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Mail, MapPin, Phone, Plus, Star, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { z } from "zod";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { Cliente, ClienteInput, TipoCliente } from "@/modules/clientes/domain/entities";
import { CLIENTES_KEY } from "@/modules/clientes/domain/query-keys";
import { actualizarCliente, crearCliente } from "@/modules/clientes/infrastructure/clientes-api";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Button } from "@/shared/components/ui/button";
import { Label } from "@/shared/components/ui/label";
import { isApiError } from "@/shared/infrastructure/http/http-error";

const FORM_ID = "formulario-cliente";

const schema = z.object({
  identificacion: z
    .string()
    .refine((valor) => valor.length === 10 || valor.length === 13, "La cédula debe tener 10 dígitos o el RUC 13"),
  nombres: z.string().min(2, "Los nombres son obligatorios"),
  tipo_cliente: z.enum(["PERSONA_NATURAL", "PERSONA_JURIDICA"]),
  razon_social: z.string().optional(),
  fecha_nacimiento: z.string().optional(),
  provincia: z.string().optional(),
  canton: z.string().optional(),
  parroquia: z.string().optional(),
  correos: z
    .array(
      z.object({
        value: z
          .string()
          .trim()
          .refine((valor) => !valor || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(valor), "Ingresa un correo válido"),
      }),
    )
    .min(1, "Debe registrar al menos un correo"),
  telefonos: z.array(z.object({ value: z.string() })),
  direcciones: z.array(z.object({ value: z.string() })),
  indice_correo_principal: z.number(),
  indice_telefono_principal: z.number(),
  indice_direccion_principal: z.number(),
  direccion_fiscal: z.string().optional(),
  telefono_fiscal: z.string().optional(),
  correo_fiscal: z.string().optional(),
  notas: z.string().optional(),
  activo: z.boolean(),
}).superRefine((values, ctx) => {
  const correos = values.correos.map((item) => item.value.trim()).filter(Boolean);
  if (correos.length === 0) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, message: "Debe registrar al menos un correo", path: ["correos"] });
  }
});

export type ClienteFormValues = z.infer<typeof schema>;

const TIPOS_CLIENTE: SimpleSelectOption<TipoCliente>[] = [
  { value: "PERSONA_NATURAL", label: "Persona natural" },
  { value: "PERSONA_JURIDICA", label: "Persona jurídica" },
];

function valoresIniciales(cliente?: Cliente | null): ClienteFormValues {
  return {
    identificacion: cliente?.identificacion ?? "",
    nombres: cliente?.nombres ?? "",
    tipo_cliente: cliente?.tipoCliente ?? "PERSONA_NATURAL",
    razon_social: cliente?.razonSocial ?? "",
    fecha_nacimiento: cliente?.fechaNacimiento ?? "",
    provincia: cliente?.provincia ?? "",
    canton: cliente?.canton ?? "",
    parroquia: cliente?.parroquia ?? "",
    correos: (cliente?.correos.length ? cliente.correos : [""]).map((value) => ({ value })),
    telefonos: (cliente?.telefonos.length ? cliente.telefonos : [""]).map((value) => ({ value })),
    direcciones: (cliente?.direcciones.length ? cliente.direcciones : [""]).map((value) => ({ value })),
    indice_correo_principal: cliente?.indiceCorreoPrincipal ?? 0,
    indice_telefono_principal: cliente?.indiceTelefonoPrincipal ?? 0,
    indice_direccion_principal: cliente?.indiceDireccionPrincipal ?? 0,
    direccion_fiscal: cliente?.direccionFiscal ?? "",
    telefono_fiscal: cliente?.telefonoFiscal ?? "",
    correo_fiscal: cliente?.correoFiscal ?? "",
    notas: cliente?.notas ?? "",
    activo: cliente?.activo ?? true,
  };
}

function aInput(values: ClienteFormValues): ClienteInput {
  return {
    identificacion: values.identificacion.trim(),
    nombres: values.nombres,
    correos: values.correos.map((item) => item.value).filter((valor) => valor.trim()),
    tipo_cliente: values.tipo_cliente,
    razon_social: values.razon_social || null,
    fecha_nacimiento: values.fecha_nacimiento || null,
    provincia: values.provincia || null,
    canton: values.canton || null,
    parroquia: values.parroquia || null,
    direcciones: values.direcciones.map((item) => item.value).filter((valor) => valor.trim()),
    telefonos: values.telefonos.map((item) => item.value).filter((valor) => valor.trim()),
    indice_correo_principal: values.indice_correo_principal,
    indice_telefono_principal: values.indice_telefono_principal,
    indice_direccion_principal: values.indice_direccion_principal,
    direccion_fiscal: values.direccion_fiscal || null,
    telefono_fiscal: values.telefono_fiscal || null,
    correo_fiscal: values.correo_fiscal || null,
    notas: values.notas || null,
    activo: values.activo,
  };
}

function textoError(error: unknown): string | undefined {
  if (!error || typeof error !== "object") {
    return undefined;
  }
  const nodo = error as { message?: unknown; root?: { message?: unknown } };
  if (typeof nodo.message === "string" && nodo.message.trim()) {
    return nodo.message;
  }
  if (typeof nodo.root?.message === "string" && nodo.root.message.trim()) {
    return nodo.root.message;
  }
  return undefined;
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

interface ListaContactosProps {
  titulo: string;
  etiqueta: string;
  icono: React.ReactNode;
  fields: { id: string }[];
  onAdd: () => void;
  onRemove: (index: number) => void;
  registerName: "correos" | "telefonos" | "direcciones";
  register: UseFormRegister<ClienteFormValues>;
  errores?: unknown;
  principal: number;
  onPrincipal: (index: number) => void;
  /** Los correos no se pasan a mayúsculas. */
  uppercase: boolean;
  requerido?: boolean;
}

function ListaContactos({
  titulo,
  etiqueta,
  icono,
  fields,
  onAdd,
  onRemove,
  registerName,
  register,
  errores,
  principal,
  onPrincipal,
  uppercase,
  requerido = false,
}: Readonly<ListaContactosProps>) {
  const errorLista = textoError(errores);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2 text-sm font-medium">
          {icono}
          {titulo}
        </span>
        <AppButton type="button" variant="outline" size="sm" leftIcon={<Plus className="h-3.5 w-3.5" />} onClick={onAdd}>
          Agregar
        </AppButton>
      </div>
      {errorLista ? <p className="text-xs text-destructive">{errorLista}</p> : null}
      {fields.map((field, index) => {
        const errorItem = textoError((errores as { [key: number]: { value?: unknown } } | undefined)?.[index]?.value);
        return (
          <div key={field.id} className="flex items-end gap-2">
            <TextField
              id={`cliente-${registerName}-${index}`}
              label={`${etiqueta} ${index + 1}`}
              required={requerido && index === 0}
              uppercase={uppercase}
              containerClassName="min-w-0 flex-1"
              error={errorItem}
              {...register(`${registerName}.${index}.value`)}
            />
            <Button type="button" variant="ghost" size="icon" onClick={() => onPrincipal(index)} title="Marcar principal">
              <Star className={`h-4 w-4 ${principal === index ? "fill-primary text-primary" : "text-muted-foreground"}`} />
            </Button>
            {fields.length > 1 ? (
              <Button type="button" variant="ghost" size="icon" onClick={() => onRemove(index)} title="Quitar">
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

interface ClienteFormModalProps {
  abierto: boolean;
  /** Cliente a editar; null para crear. */
  cliente: Cliente | null;
  onCerrar: () => void;
}

/** Modal para crear o editar un cliente. Guarda con React Query y refresca el listado al terminar. */
export function ClienteFormModal({ abierto, cliente, onCerrar }: Readonly<ClienteFormModalProps>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const form = useForm<ClienteFormValues>({
    resolver: zodResolver(schema),
    defaultValues: valoresIniciales(cliente),
    mode: "onSubmit",
    reValidateMode: "onChange",
  });
  const correos = useFieldArray({ control: form.control, name: "correos" });
  const telefonos = useFieldArray({ control: form.control, name: "telefonos" });
  const direcciones = useFieldArray({ control: form.control, name: "direcciones" });
  const mensajesError = recolectarMensajes(form.formState.errors);
  const esFichaIncompleta = Boolean(cliente && !cliente.identificacion);

  useEffect(() => {
    if (abierto) {
      form.reset(valoresIniciales(cliente));
    }
  }, [abierto, cliente, form]);

  const guardar = useMutation({
    mutationFn: (values: ClienteFormValues) => {
      const body = aInput(values);
      return cliente ? actualizarCliente(token, cliente.id, body) : crearCliente(token, body);
    },
    onSuccess: () => {
      toast.success(cliente ? "Cliente actualizado" : "Cliente registrado");
      void queryClient.invalidateQueries({ queryKey: [CLIENTES_KEY] });
      onCerrar();
    },
    onError: (error) => {
      toast.error(isApiError(error) ? error.message : "No se pudo guardar el cliente");
    },
  });

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente && !guardar.isPending) onCerrar();
      }}
      title={cliente ? "Editar cliente" : "Nuevo cliente"}
      description="Solo cédula, nombres y un correo son obligatorios."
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
              document.getElementById("cliente-form-errores")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            });
          },
        )}
      >
        {form.formState.isSubmitted && mensajesError.length > 0 ? (
          <div id="cliente-form-errores">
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
          <h3 className="text-sm font-semibold text-primary">Identidad</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              id="cliente-identificacion"
              label="Cédula / RUC"
              required={!esFichaIncompleta}
              hint={esFichaIncompleta ? "Ficha creada desde una orden. Completa cédula y correo cuando los tengas; puedes guardar solo el nombre." : undefined}
              inputMode="numeric"
              maxLength={13}
              error={form.formState.errors.identificacion?.message}
              {...form.register("identificacion")}
            />
            <div className="flex flex-col gap-2">
              <Label htmlFor="cliente-tipo">Tipo</Label>
              <Controller
                control={form.control}
                name="tipo_cliente"
                render={({ field }) => (
                  <SimpleSelect
                    id="cliente-tipo"
                    options={TIPOS_CLIENTE}
                    value={field.value}
                    onChange={(valor) => {
                      if (valor) field.onChange(valor);
                    }}
                  />
                )}
              />
            </div>
            <div className="sm:col-span-2">
              <TextField
                id="cliente-nombres"
                label="Nombres"
                required
                maxLength={255}
                error={form.formState.errors.nombres?.message}
                {...form.register("nombres")}
              />
            </div>
            <TextField id="cliente-razon-social" label="Razón social" {...form.register("razon_social")} />
            <TextField id="cliente-fecha-nacimiento" label="Fecha de nacimiento" type="date" {...form.register("fecha_nacimiento")} />
          </div>
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Ubicación</h3>
          <div className="grid gap-4 sm:grid-cols-3">
            <TextField id="cliente-provincia" label="Provincia" {...form.register("provincia")} />
            <TextField id="cliente-canton" label="Cantón" {...form.register("canton")} />
            <TextField id="cliente-parroquia" label="Parroquia" {...form.register("parroquia")} />
          </div>
        </section>

        <section className="space-y-5">
          <h3 className="text-sm font-semibold text-primary">Contactos</h3>
          <ListaContactos
            titulo="Correos"
            etiqueta="Correo"
            requerido
            uppercase={false}
            icono={<Mail className="h-4 w-4 text-primary" />}
            fields={correos.fields}
            onAdd={() => correos.append({ value: "" })}
            onRemove={correos.remove}
            registerName="correos"
            register={form.register}
            errores={form.formState.errors.correos}
            principal={form.watch("indice_correo_principal")}
            onPrincipal={(index) => form.setValue("indice_correo_principal", index)}
          />
          <ListaContactos
            titulo="Teléfonos"
            etiqueta="Teléfono"
            uppercase
            icono={<Phone className="h-4 w-4 text-primary" />}
            fields={telefonos.fields}
            onAdd={() => telefonos.append({ value: "" })}
            onRemove={telefonos.remove}
            registerName="telefonos"
            register={form.register}
            errores={form.formState.errors.telefonos}
            principal={form.watch("indice_telefono_principal")}
            onPrincipal={(index) => form.setValue("indice_telefono_principal", index)}
          />
          <ListaContactos
            titulo="Direcciones"
            etiqueta="Dirección"
            uppercase
            icono={<MapPin className="h-4 w-4 text-primary" />}
            fields={direcciones.fields}
            onAdd={() => direcciones.append({ value: "" })}
            onRemove={direcciones.remove}
            registerName="direcciones"
            register={form.register}
            errores={form.formState.errors.direcciones}
            principal={form.watch("indice_direccion_principal")}
            onPrincipal={(index) => form.setValue("indice_direccion_principal", index)}
          />
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Datos fiscales y notas</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <TextField id="cliente-direccion-fiscal" label="Dirección fiscal" {...form.register("direccion_fiscal")} />
            </div>
            <TextField id="cliente-telefono-fiscal" label="Teléfono fiscal" {...form.register("telefono_fiscal")} />
            <TextField id="cliente-correo-fiscal" label="Correo fiscal" uppercase={false} {...form.register("correo_fiscal")} />
            <div className="sm:col-span-2">
              <TextareaField id="cliente-notas" label="Notas" rows={3} {...form.register("notas")} />
            </div>
          </div>
        </section>
      </form>
    </AppModal>
  );
}
