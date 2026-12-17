"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { PlusIcon, Trash2Icon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { AsyncSelect } from "@/shared/components/async-select";
import { AppButton } from "@/shared/components/app-button";
import { FormField } from "@/shared/components/form-field";
import { InfoPanel } from "@/shared/components/info-panel";
import { MoneyInput } from "@/shared/components/money-input";
import { SectionCard } from "@/shared/components/section-card";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type {
  DetalleNota,
  ItemCatalogoNota,
  ItemNotaInput,
  NotaInput,
  ProveedorOpcionNota,
  TipoImpuesto,
  VistaPreviaNota,
} from "../../domain/entities";
import { NOTAS_KEY } from "../../domain/query-keys";
import { TIPO_IMPUESTO_OPCIONES } from "../../domain/status";
import { notasVentaCompraApi } from "../../infrastructure/notas-venta-compra-api";
import { mensajeErrorNota } from "../hooks/use-notas";

const TIPOS_IMPUESTO = ["0", "5", "15", "no_objeto", "exento_iva"] as const;
const PATRON_DECIMAL = /^\d+(\.\d{1,2})?$/;
const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const TIEMPO_DEBOUNCE_MS = 400;

const itemEsquema = z
  .object({
    productoId: z.number().nullable(),
    servicioId: z.number().nullable(),
    nombre: z.string(),
    codigo: z.string().max(50, "Máximo 50 caracteres"),
    descripcion: z.string().max(500, "Máximo 500 caracteres"),
    bodegaId: z.number().nullable(),
    cantidad: z.string().refine((valor) => PATRON_DECIMAL.test(valor) && Number(valor) > 0, "Cantidad mayor a cero"),
    precioUnitario: z.string().refine((valor) => PATRON_DECIMAL.test(valor), "Precio no válido"),
    descuentoPorcentaje: z
      .string()
      .refine((valor) => valor === "" || (PATRON_DECIMAL.test(valor) && Number(valor) <= 100), "Descuento entre 0 y 100"),
    tipoImpuesto: z.enum(TIPOS_IMPUESTO),
  })
  .refine((item) => item.productoId !== null || item.servicioId !== null, {
    message: "Seleccione un producto o servicio",
    path: ["nombre"],
  });

const esquema = z.object({
  numeroNota: z.string().trim().min(1, "El número de nota es obligatorio").max(40, "Máximo 40 caracteres"),
  proveedorId: z.number().nullable().refine((valor) => Boolean(valor), "Seleccione un proveedor"),
  proveedorNombre: z.string(),
  fechaEmision: z.string().regex(PATRON_FECHA, "La fecha de emisión es obligatoria"),
  fechaVencimiento: z.string(),
  fechaPago: z.string(),
  tipoCreditoId: z.number().nullable(),
  bodegaId: z.number().nullable(),
  formaPagoId: z.number().nullable(),
  numeroAutorizacion: z.string().max(60, "Máximo 60 caracteres"),
  notas: z.string().max(1000, "Máximo 1000 caracteres"),
  items: z.array(itemEsquema).min(1, "Agregue al menos un ítem").max(200, "Máximo 200 ítems"),
});

type Valores = z.infer<typeof esquema>;
type ItemValores = Valores["items"][number];

const ITEM_VACIO: ItemValores = {
  productoId: null,
  servicioId: null,
  nombre: "",
  codigo: "",
  descripcion: "",
  bodegaId: null,
  cantidad: "1",
  precioUnitario: "0",
  descuentoPorcentaje: "0",
  tipoImpuesto: "15",
};

/** Fecha de hoy en zona local, YYYY-MM-DD. */
function hoyLocal(): string {
  const hoy = new Date();
  const mes = String(hoy.getMonth() + 1).padStart(2, "0");
  const dia = String(hoy.getDate()).padStart(2, "0");
  return `${hoy.getFullYear()}-${mes}-${dia}`;
}

function mayus(valor: string): string {
  return valor.trim().toUpperCase();
}

function opcionalTexto(valor: string): string | null {
  const limpio = mayus(valor);
  return limpio === "" ? null : limpio;
}

function opcionalFecha(valor: string): string | null {
  return valor === "" ? null : valor;
}

function claveCatalogo(item: ItemValores): string | null {
  if (item.productoId !== null) return `P-${item.productoId}`;
  if (item.servicioId !== null) return `S-${item.servicioId}`;
  return null;
}

/** Convierte los valores del formulario en el cuerpo de borrador. Solo se llama con valores válidos. */
function aEntrada(valores: Valores): NotaInput {
  return {
    numeroNota: mayus(valores.numeroNota),
    proveedorId: valores.proveedorId ?? 0,
    fechaEmision: valores.fechaEmision,
    fechaVencimiento: opcionalFecha(valores.fechaVencimiento),
    fechaPago: opcionalFecha(valores.fechaPago),
    tipoCreditoId: valores.tipoCreditoId,
    bodegaId: valores.bodegaId,
    formaPagoId: valores.formaPagoId,
    numeroAutorizacion: opcionalTexto(valores.numeroAutorizacion),
    notas: opcionalTexto(valores.notas),
    items: valores.items.map(
      (item): ItemNotaInput => ({
        productoId: item.productoId,
        servicioId: item.servicioId,
        bodegaId: item.bodegaId,
        codigo: opcionalTexto(item.codigo),
        // El backend exige descripción en cada línea: si falta, se usa el nombre del catálogo.
        descripcion: opcionalTexto(item.descripcion) ?? opcionalTexto(item.nombre),
        cantidad: item.cantidad,
        precioUnitario: item.precioUnitario,
        descuentoPorcentaje: item.descuentoPorcentaje === "" ? "0" : item.descuentoPorcentaje,
        tipoImpuesto: item.tipoImpuesto,
      }),
    ),
  };
}

function valoresIniciales(detalle: DetalleNota | null): Valores {
  if (!detalle) {
    return {
      numeroNota: "",
      proveedorId: null,
      proveedorNombre: "",
      fechaEmision: hoyLocal(),
      fechaVencimiento: "",
      fechaPago: "",
      tipoCreditoId: null,
      bodegaId: null,
      formaPagoId: null,
      numeroAutorizacion: "",
      notas: "",
      items: [{ ...ITEM_VACIO }],
    };
  }
  return {
    numeroNota: detalle.numeroNota,
    proveedorId: detalle.proveedor.id,
    proveedorNombre: detalle.proveedor.nombre,
    fechaEmision: detalle.fechaEmision,
    fechaVencimiento: detalle.fechaVencimiento ?? "",
    fechaPago: detalle.fechaPago ?? "",
    tipoCreditoId: detalle.tipoCredito?.id ?? null,
    bodegaId: detalle.bodega?.id ?? null,
    formaPagoId: detalle.formaPago?.id ?? null,
    numeroAutorizacion: detalle.numeroAutorizacion ?? "",
    notas: detalle.notas ?? "",
    items: detalle.items.map((item) => ({
      productoId: item.productoId,
      servicioId: item.servicioId,
      nombre: item.descripcion,
      codigo: item.codigo ?? "",
      descripcion: item.descripcion,
      bodegaId: item.bodegaId,
      cantidad: String(item.cantidad),
      precioUnitario: String(item.precioUnitario),
      descuentoPorcentaje: String(item.descuentoPorcentaje),
      tipoImpuesto: TIPOS_IMPUESTO.includes(item.tipoImpuesto as TipoImpuesto)
        ? (item.tipoImpuesto as ItemValores["tipoImpuesto"])
        : "15",
    })),
  };
}

function opcionesSelect(lista: { id: number; nombre: string }[] | undefined) {
  return (lista ?? []).map((item) => ({ value: item.id, label: item.nombre }));
}

interface NotaFormProps {
  formId: string;
  detalle: DetalleNota | null;
  onSubmit: (input: NotaInput) => void;
}

/** Formulario de borrador de nota de venta en compras: datos, ítems y cronograma de cuotas en vivo. */
export function NotaForm({ formId, detalle, onSubmit }: Readonly<NotaFormProps>) {
  const { register, control, handleSubmit, setValue, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciales(detalle),
  });
  const errores = formState.errors;
  const { fields, append, remove } = useFieldArray({ control, name: "items" });

  const valores = useWatch({ control });
  const proveedorId = useWatch({ control, name: "proveedorId" });

  const catalogoTiposCredito = useQuery({ queryKey: [NOTAS_KEY, "catalogo", "tipos-credito"], queryFn: () => notasVentaCompraApi.listarTiposCredito() });
  const catalogoBodegas = useQuery({ queryKey: [NOTAS_KEY, "catalogo", "bodegas"], queryFn: () => notasVentaCompraApi.listarBodegas() });
  const catalogoFormasPago = useQuery({ queryKey: [NOTAS_KEY, "catalogo", "formas-pago"], queryFn: () => notasVentaCompraApi.listarFormasPago() });

  // Vista previa en vivo: solo con datos válidos, con debounce para no pedir en cada tecla.
  const claveEntrada = useMemo(() => {
    const resultado = esquema.safeParse(valores);
    return resultado.success ? JSON.stringify(aEntrada(resultado.data)) : null;
  }, [valores]);
  const [claveDiferida, setClaveDiferida] = useState<string | null>(null);
  useEffect(() => {
    const temporizador = setTimeout(() => setClaveDiferida(claveEntrada), TIEMPO_DEBOUNCE_MS);
    return () => clearTimeout(temporizador);
  }, [claveEntrada]);

  const previa = useQuery({
    queryKey: [NOTAS_KEY, "vista-previa", claveDiferida],
    queryFn: (): Promise<VistaPreviaNota> => {
      if (claveDiferida === null) throw new Error("SIN DATOS PARA LA VISTA PREVIA");
      return notasVentaCompraApi.vistaPrevia(JSON.parse(claveDiferida) as NotaInput);
    },
    enabled: claveDiferida !== null,
    retry: false,
  });

  function seleccionarItem(indice: number, item: ItemCatalogoNota | null) {
    if (item === null) {
      setValue(`items.${indice}.productoId`, null);
      setValue(`items.${indice}.servicioId`, null);
      setValue(`items.${indice}.nombre`, "");
      return;
    }
    setValue(`items.${indice}.productoId`, item.tipo === "PRODUCTO" ? item.id : null);
    setValue(`items.${indice}.servicioId`, item.tipo === "SERVICIO" ? item.id : null);
    setValue(`items.${indice}.nombre`, item.nombre);
    setValue(`items.${indice}.codigo`, item.codigo ?? "");
    setValue(`items.${indice}.descripcion`, item.nombre);
    setValue(
      `items.${indice}.tipoImpuesto`,
      TIPOS_IMPUESTO.includes(item.tipoImpuesto as TipoImpuesto) ? (item.tipoImpuesto as ItemValores["tipoImpuesto"]) : "15",
    );
    if (item.precioCompra !== null) setValue(`items.${indice}.precioUnitario`, String(item.precioCompra));
  }

  return (
    <form id={formId} noValidate className="flex flex-col gap-4" onSubmit={handleSubmit((datos) => onSubmit(aEntrada(datos)))}>
      <SectionCard title="Datos del documento">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <TextField id="nota-numero" label="Número" required uppercase maxLength={40} error={errores.numeroNota?.message} {...register("numeroNota")} />
          <FormField label="Proveedor" htmlFor="nota-proveedor" required error={errores.proveedorId?.message}>
            <Controller
              control={control}
              name="proveedorId"
              render={({ field }) => (
                <AsyncSelect<ProveedorOpcionNota>
                  id="nota-proveedor"
                  value={field.value}
                  selectedLabel={valores.proveedorNombre || null}
                  uppercase
                  fetcher={(search) => notasVentaCompraApi.buscarProveedores(search)}
                  getValue={(proveedor) => proveedor.id}
                  getLabel={(proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`}
                  queryKey={[NOTAS_KEY, "proveedores-formulario"]}
                  placeholder="Buscar proveedor (3+ caracteres)…"
                  ariaInvalid={Boolean(errores.proveedorId)}
                  onChange={(proveedor) => {
                    field.onChange(proveedor?.id ?? null);
                    setValue("proveedorNombre", proveedor ? proveedor.nombre : "");
                  }}
                />
              )}
            />
          </FormField>
          <FormField label="Fecha emisión" htmlFor="nota-emision" required error={errores.fechaEmision?.message}>
            <input id="nota-emision" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaEmision")} />
          </FormField>
          <FormField label="Fecha vencimiento" htmlFor="nota-vencimiento">
            <input id="nota-vencimiento" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaVencimiento")} />
          </FormField>
          <FormField label="Fecha de pago" htmlFor="nota-pago">
            <input id="nota-pago" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaPago")} />
          </FormField>
          <FormField label="Tipo de crédito" htmlFor="nota-credito">
            <Controller
              control={control}
              name="tipoCreditoId"
              render={({ field }) => (
                <SimpleSelect id="nota-credito" options={opcionesSelect(catalogoTiposCredito.data)} value={field.value} placeholder="Contado" clearable onChange={field.onChange} />
              )}
            />
          </FormField>
          <FormField label="Bodega" htmlFor="nota-bodega">
            <Controller
              control={control}
              name="bodegaId"
              render={({ field }) => (
                <SimpleSelect id="nota-bodega" options={opcionesSelect(catalogoBodegas.data)} value={field.value} placeholder="Seleccione" clearable onChange={field.onChange} />
              )}
            />
          </FormField>
          <FormField label="Forma de pago" htmlFor="nota-forma-pago">
            <Controller
              control={control}
              name="formaPagoId"
              render={({ field }) => (
                <SimpleSelect id="nota-forma-pago" options={opcionesSelect(catalogoFormasPago.data)} value={field.value} placeholder="Seleccione" clearable onChange={field.onChange} />
              )}
            />
          </FormField>
          <TextField id="nota-autorizacion" label="Autorización" uppercase maxLength={60} error={errores.numeroAutorizacion?.message} {...register("numeroAutorizacion")} />
          <div className="sm:col-span-2 lg:col-span-2">
            <TextareaField id="nota-notas" label="Notas" uppercase rows={2} maxLength={1000} error={errores.notas?.message} {...register("notas")} />
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Ítems"
        required
        actions={
          <AppButton type="button" variant="outline" size="sm" leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => append({ ...ITEM_VACIO })}>
            Agregar ítem
          </AppButton>
        }
      >
        {errores.items?.message ? <p className="mb-3 text-sm text-destructive">{errores.items.message}</p> : null}
        <div className="flex flex-col gap-4">
          {fields.map((campo, indice) => {
            const item = (valores.items?.[indice] ?? ITEM_VACIO) as ItemValores;
            const errorItem = errores.items?.[indice];
            return (
              <div key={campo.id} className="grid gap-3 rounded-md border border-border p-3 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr_1.2fr_1.2fr_auto]">
                <FormField label="Producto / servicio" htmlFor={`nota-item-${indice}`} required error={errorItem?.nombre?.message}>
                  <AsyncSelect<ItemCatalogoNota>
                    id={`nota-item-${indice}`}
                    value={claveCatalogo(item)}
                    selectedLabel={item.nombre || null}
                    uppercase
                    fetcher={(search) => notasVentaCompraApi.buscarItems(search, proveedorId ?? null)}
                    getValue={(catalogo) => `${catalogo.tipo === "PRODUCTO" ? "P" : "S"}-${catalogo.id}`}
                    getLabel={(catalogo) => `${catalogo.codigo ? `${catalogo.codigo} · ` : ""}${catalogo.nombre}`}
                    queryKey={[NOTAS_KEY, "items-formulario", proveedorId]}
                    placeholder="Buscar (3+ caracteres)…"
                    ariaInvalid={Boolean(errorItem?.nombre)}
                    onChange={(catalogo) => seleccionarItem(indice, catalogo)}
                  />
                </FormField>
                <FormField label="Cantidad" htmlFor={`nota-cantidad-${indice}`} required error={errorItem?.cantidad?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.cantidad`}
                    render={({ field }) => <MoneyInput id={`nota-cantidad-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.cantidad)} />}
                  />
                </FormField>
                <FormField label="Precio unitario" htmlFor={`nota-precio-${indice}`} required error={errorItem?.precioUnitario?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.precioUnitario`}
                    render={({ field }) => <MoneyInput id={`nota-precio-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.precioUnitario)} />}
                  />
                </FormField>
                <FormField label="Descuento %" htmlFor={`nota-descuento-${indice}`} error={errorItem?.descuentoPorcentaje?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.descuentoPorcentaje`}
                    render={({ field }) => <MoneyInput id={`nota-descuento-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.descuentoPorcentaje)} />}
                  />
                </FormField>
                <FormField label="Impuesto" htmlFor={`nota-impuesto-${indice}`} required>
                  <Controller
                    control={control}
                    name={`items.${indice}.tipoImpuesto`}
                    render={({ field }) => (
                      <SimpleSelect
                        id={`nota-impuesto-${indice}`}
                        options={TIPO_IMPUESTO_OPCIONES.map((o) => ({ value: o.value, label: o.label }))}
                        value={field.value}
                        onChange={(valor) => {
                          if (valor) field.onChange(valor);
                        }}
                      />
                    )}
                  />
                </FormField>
                <FormField label="Bodega" htmlFor={`nota-item-bodega-${indice}`}>
                  <Controller
                    control={control}
                    name={`items.${indice}.bodegaId`}
                    render={({ field }) => (
                      <SimpleSelect
                        id={`nota-item-bodega-${indice}`}
                        options={opcionesSelect(catalogoBodegas.data)}
                        value={field.value}
                        placeholder="Sin bodega"
                        clearable
                        onChange={field.onChange}
                      />
                    )}
                  />
                </FormField>
                <div className="flex items-end">
                  <AppButton type="button" variant="ghost" size="sm" aria-label="Quitar ítem" onClick={() => remove(indice)} disabled={fields.length <= 1} leftIcon={<Trash2Icon className="h-4 w-4" />}>
                    Quitar
                  </AppButton>
                </div>
                <div className="sm:col-span-2 lg:col-span-7 text-xs text-muted-foreground">{item.codigo ? `Código: ${item.codigo}` : "Sin código"}</div>
              </div>
            );
          })}
        </div>
      </SectionCard>

      <SectionCard title="Cronograma de cuotas" dense>
        {previa.isError ? (
          <InfoPanel title="Aviso de la vista previa" tone="warning">
            {mensajeErrorNota(previa.error)}
          </InfoPanel>
        ) : previa.data && previa.data.cronograma.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold"># CUOTA</th>
                  <th className="px-2 py-2 font-semibold">VENCE</th>
                  <th className="px-2 py-2 text-right font-semibold">MONTO</th>
                  <th className="px-2 py-2 text-right font-semibold">SALDO</th>
                </tr>
              </thead>
              <tbody>
                {previa.data.cronograma.map((cuota) => (
                  <tr key={cuota.numeroCuota} className="border-b border-border/60">
                    <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Complete proveedor, fecha e ítems para ver el cronograma.</p>
        )}
        {previa.data ? (
          <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-muted-foreground">Subtotal</dt>
              <dd className="tabular-nums">{formatearDinero(previa.data.totales.subtotal)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">I.V.A.</dt>
              <dd className="tabular-nums">{formatearDinero(previa.data.totales.iva)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Total</dt>
              <dd className="font-semibold tabular-nums">{formatearDinero(previa.data.totales.total)}</dd>
            </div>
          </dl>
        ) : null}
      </SectionCard>
    </form>
  );
}
