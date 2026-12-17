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
import { Switch } from "@/shared/components/ui/switch";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type {
  CompraInput,
  DetalleCompra,
  ItemCatalogoCompra,
  ItemCompraInput,
  ProveedorOpcion,
  TipoImpuesto,
  VistaPreviaCompra,
} from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { TIPO_IMPUESTO_OPCIONES } from "../../domain/status";
import { comprasApi } from "../../infrastructure/compras-api";
import { mensajeErrorCompra } from "../hooks/use-compras";
import { aFormatoOracion } from "@/shared/lib/formato";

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
  numeroDocumento: z.string().trim().min(1, "El número de documento es obligatorio").max(40, "Máximo 40 caracteres"),
  proveedorId: z.number().nullable().refine((valor) => Boolean(valor), "Seleccione un proveedor"),
  proveedorNombre: z.string(),
  fechaEmision: z.string().regex(PATRON_FECHA, "La fecha de emisión es obligatoria"),
  fechaVencimiento: z.string(),
  fechaPago: z.string(),
  tipoCreditoId: z.number().nullable(),
  sustentoTributarioId: z.number().nullable(),
  bodegaId: z.number().nullable(),
  formaPagoId: z.number().nullable(),
  numeroAutorizacion: z.string().max(60, "Máximo 60 caracteres"),
  notas: z.string().max(1000, "Máximo 1000 caracteres"),
  terminos: z.string().max(1000, "Máximo 1000 caracteres"),
  retencionesIds: z.array(z.number()),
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
function aEntrada(valores: Valores): CompraInput {
  return {
    numeroDocumento: mayus(valores.numeroDocumento),
    proveedorId: valores.proveedorId ?? 0,
    fechaEmision: valores.fechaEmision,
    fechaVencimiento: opcionalFecha(valores.fechaVencimiento),
    fechaPago: opcionalFecha(valores.fechaPago),
    tipoCreditoId: valores.tipoCreditoId,
    sustentoTributarioId: valores.sustentoTributarioId,
    bodegaId: valores.bodegaId,
    formaPagoId: valores.formaPagoId,
    numeroAutorizacion: opcionalTexto(valores.numeroAutorizacion),
    notas: opcionalTexto(valores.notas),
    terminos: opcionalTexto(valores.terminos),
    retencionesIds: valores.retencionesIds,
    items: valores.items.map(
      (item): ItemCompraInput => ({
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

function valoresIniciales(detalle: DetalleCompra | null): Valores {
  if (!detalle) {
    return {
      numeroDocumento: "",
      proveedorId: null,
      proveedorNombre: "",
      fechaEmision: hoyLocal(),
      fechaVencimiento: "",
      fechaPago: "",
      tipoCreditoId: null,
      sustentoTributarioId: null,
      bodegaId: null,
      formaPagoId: null,
      numeroAutorizacion: "",
      notas: "",
      terminos: "",
      retencionesIds: [],
      items: [{ ...ITEM_VACIO }],
    };
  }
  return {
    numeroDocumento: detalle.numeroDocumento,
    proveedorId: detalle.proveedor.id,
    proveedorNombre: detalle.proveedor.nombre,
    fechaEmision: detalle.fechaEmision,
    fechaVencimiento: detalle.fechaVencimiento ?? "",
    fechaPago: detalle.fechaPago ?? "",
    tipoCreditoId: detalle.tipoCredito?.id ?? null,
    sustentoTributarioId: detalle.sustento?.id ?? null,
    bodegaId: detalle.bodega?.id ?? null,
    formaPagoId: detalle.formaPago?.id ?? null,
    numeroAutorizacion: detalle.numeroAutorizacion ?? "",
    notas: detalle.notas ?? "",
    terminos: detalle.terminos ?? "",
    retencionesIds: detalle.retenciones.map((retencion) => retencion.tipoRetencionId),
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

interface CompraFormProps {
  formId: string;
  detalle: DetalleCompra | null;
  onSubmit: (input: CompraInput) => void;
}

/** Formulario de borrador de compra: datos, ítems, retenciones y vista previa en vivo (cronograma y retenciones). */
export function CompraForm({ formId, detalle, onSubmit }: Readonly<CompraFormProps>) {
  const { register, control, handleSubmit, setValue, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciales(detalle),
  });
  const errores = formState.errors;
  const { fields, append, remove } = useFieldArray({ control, name: "items" });

  const valores = useWatch({ control });
  const proveedorId = useWatch({ control, name: "proveedorId" });

  const catalogoTiposCredito = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "tipos-credito"], queryFn: () => comprasApi.listarTiposCredito() });
  const catalogoSustentos = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "sustentos"], queryFn: () => comprasApi.listarSustentos() });
  const catalogoBodegas = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "bodegas"], queryFn: () => comprasApi.listarBodegas() });
  const catalogoFormasPago = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "formas-pago"], queryFn: () => comprasApi.listarFormasPago() });
  const catalogoRetenciones = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "tipos-retencion"], queryFn: () => comprasApi.listarTiposRetencion() });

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
    queryKey: [COMPRAS_KEY, "vista-previa", claveDiferida],
    queryFn: (): Promise<VistaPreviaCompra> => {
      if (claveDiferida === null) throw new Error("SIN DATOS PARA LA VISTA PREVIA");
      return comprasApi.vistaPrevia(JSON.parse(claveDiferida) as CompraInput);
    },
    enabled: claveDiferida !== null,
    retry: false,
  });

  const totalRetenido = (previa.data?.retenciones ?? []).reduce((suma, ret) => suma + ret.valorRetenido, 0);
  const netoPorPagar = previa.data ? previa.data.totales.total - totalRetenido : null;

  function seleccionarItem(indice: number, item: ItemCatalogoCompra | null) {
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
    setValue(`items.${indice}.tipoImpuesto`, TIPOS_IMPUESTO.includes(item.tipoImpuesto as TipoImpuesto)
      ? (item.tipoImpuesto as ItemValores["tipoImpuesto"])
      : "15");
    if (item.precioCompra !== null) setValue(`items.${indice}.precioUnitario`, String(item.precioCompra));
  }

  const retencionesSeleccionadas = valores.retencionesIds ?? [];

  return (
    <form
      id={formId}
      noValidate
      className="flex flex-col gap-4"
      onSubmit={handleSubmit((datos) => onSubmit(aEntrada(datos)))}
    >
      <SectionCard title="Datos del documento">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <TextField
            id="compra-numero"
            label="Núm. documento"
            required
            uppercase
            maxLength={40}
            error={errores.numeroDocumento?.message}
            {...register("numeroDocumento")}
          />
          <FormField label="Proveedor" htmlFor="compra-proveedor" required error={errores.proveedorId?.message}>
            <Controller
              control={control}
              name="proveedorId"
              render={({ field }) => (
                <AsyncSelect<ProveedorOpcion>
                  id="compra-proveedor"
                  value={field.value}
                  selectedLabel={valores.proveedorNombre || null}
                  uppercase
                  fetcher={(search) => comprasApi.buscarProveedores(search)}
                  getValue={(proveedor) => proveedor.id}
                  getLabel={(proveedor) => `${proveedor.identificacion} · ${proveedor.nombre}`}
                  queryKey={[COMPRAS_KEY, "proveedores-formulario"]}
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
          <FormField label="Sustento tributario" htmlFor="compra-sustento">
            <Controller
              control={control}
              name="sustentoTributarioId"
              render={({ field }) => (
                <SimpleSelect
                  id="compra-sustento"
                  options={opcionesSelect(catalogoSustentos.data)}
                  value={field.value}
                  placeholder="Seleccione"
                  clearable
                  onChange={field.onChange}
                />
              )}
            />
          </FormField>
          <FormField label="Fecha emisión" htmlFor="compra-emision" required error={errores.fechaEmision?.message}>
            <input id="compra-emision" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaEmision")} />
          </FormField>
          <FormField label="Fecha vencimiento" htmlFor="compra-vencimiento">
            <input id="compra-vencimiento" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaVencimiento")} />
          </FormField>
          <FormField label="Fecha de pago" htmlFor="compra-pago">
            <input id="compra-pago" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaPago")} />
          </FormField>
          <FormField label="Tipo de crédito" htmlFor="compra-credito">
            <Controller
              control={control}
              name="tipoCreditoId"
              render={({ field }) => (
                <SimpleSelect
                  id="compra-credito"
                  options={opcionesSelect(catalogoTiposCredito.data)}
                  value={field.value}
                  placeholder="Contado"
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
                <SimpleSelect
                  id="compra-bodega"
                  options={opcionesSelect(catalogoBodegas.data)}
                  value={field.value}
                  placeholder="Seleccione"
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
                <SimpleSelect
                  id="compra-forma-pago"
                  options={opcionesSelect(catalogoFormasPago.data)}
                  value={field.value}
                  placeholder="Seleccione"
                  clearable
                  onChange={field.onChange}
                />
              )}
            />
          </FormField>
          <TextField
            id="compra-autorizacion"
            label="Núm. autorización"
            uppercase
            maxLength={60}
            error={errores.numeroAutorizacion?.message}
            {...register("numeroAutorizacion")}
          />
          <div className="sm:col-span-2 lg:col-span-1">
            <TextareaField id="compra-notas" label="Notas" uppercase rows={2} maxLength={1000} error={errores.notas?.message} {...register("notas")} />
          </div>
          <div className="sm:col-span-2 lg:col-span-2">
            <TextareaField id="compra-terminos" label="Términos" uppercase rows={2} maxLength={1000} error={errores.terminos?.message} {...register("terminos")} />
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Ítems"
        required
        actions={
          <AppButton
            type="button"
            variant="outline"
            size="sm"
            leftIcon={<PlusIcon className="h-4 w-4" />}
            onClick={() => append({ ...ITEM_VACIO })}
          >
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
                <FormField label="Producto / servicio" htmlFor={`compra-item-${indice}`} required error={errorItem?.nombre?.message}>
                  <AsyncSelect<ItemCatalogoCompra>
                    id={`compra-item-${indice}`}
                    value={claveCatalogo(item)}
                    selectedLabel={item.nombre || null}
                    uppercase
                    fetcher={(search) => comprasApi.buscarItems(search, proveedorId ?? null)}
                    getValue={(catalogo) => `${catalogo.tipo === "PRODUCTO" ? "P" : "S"}-${catalogo.id}`}
                    getLabel={(catalogo) => `${catalogo.codigo ? `${catalogo.codigo} · ` : ""}${catalogo.nombre}`}
                    queryKey={[COMPRAS_KEY, "items-formulario", proveedorId]}
                    placeholder="Buscar (3+ caracteres)…"
                    ariaInvalid={Boolean(errorItem?.nombre)}
                    onChange={(catalogo) => seleccionarItem(indice, catalogo)}
                  />
                </FormField>
                <FormField label="Cantidad" htmlFor={`compra-cantidad-${indice}`} required error={errorItem?.cantidad?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.cantidad`}
                    render={({ field }) => (
                      <MoneyInput id={`compra-cantidad-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.cantidad)} />
                    )}
                  />
                </FormField>
                <FormField label="Precio unitario" htmlFor={`compra-precio-${indice}`} required error={errorItem?.precioUnitario?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.precioUnitario`}
                    render={({ field }) => (
                      <MoneyInput id={`compra-precio-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.precioUnitario)} />
                    )}
                  />
                </FormField>
                <FormField label="Descuento %" htmlFor={`compra-descuento-${indice}`} error={errorItem?.descuentoPorcentaje?.message}>
                  <Controller
                    control={control}
                    name={`items.${indice}.descuentoPorcentaje`}
                    render={({ field }) => (
                      <MoneyInput id={`compra-descuento-${indice}`} value={field.value} onChange={field.onChange} ariaInvalid={Boolean(errorItem?.descuentoPorcentaje)} />
                    )}
                  />
                </FormField>
                <FormField label="Impuesto" htmlFor={`compra-impuesto-${indice}`} required>
                  <Controller
                    control={control}
                    name={`items.${indice}.tipoImpuesto`}
                    render={({ field }) => (
                      <SimpleSelect
                        id={`compra-impuesto-${indice}`}
                        options={TIPO_IMPUESTO_OPCIONES.map((o) => ({ value: o.value, label: o.label }))}
                        value={field.value}
                        onChange={(valor) => {
                          if (valor) field.onChange(valor);
                        }}
                      />
                    )}
                  />
                </FormField>
                <FormField label="Bodega" htmlFor={`compra-item-bodega-${indice}`}>
                  <Controller
                    control={control}
                    name={`items.${indice}.bodegaId`}
                    render={({ field }) => (
                      <SimpleSelect
                        id={`compra-item-bodega-${indice}`}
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
                  <AppButton
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label="Quitar ítem"
                    onClick={() => remove(indice)}
                    disabled={fields.length <= 1}
                    leftIcon={<Trash2Icon className="h-4 w-4" />}
                  >
                    Quitar
                  </AppButton>
                </div>
                <div className="sm:col-span-2 lg:col-span-7 text-xs text-muted-foreground">
                  {item.codigo ? `Código: ${item.codigo}` : "Sin código"}
                </div>
              </div>
            );
          })}
        </div>
      </SectionCard>

      <SectionCard title="Retenciones">
        {catalogoRetenciones.data && catalogoRetenciones.data.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {catalogoRetenciones.data.map((tipo) => (
              <FormField key={tipo.id} label={`${tipo.tipo} · ${tipo.codigoSri} · ${tipo.porcentaje}%`} htmlFor={`compra-retencion-${tipo.id}`}>
                <div className="flex items-center gap-3">
                  <Switch
                    id={`compra-retencion-${tipo.id}`}
                    checked={retencionesSeleccionadas.includes(tipo.id)}
                    onCheckedChange={(activo) =>
                      setValue(
                        "retencionesIds",
                        activo
                          ? [...retencionesSeleccionadas, tipo.id]
                          : retencionesSeleccionadas.filter((id) => id !== tipo.id),
                        { shouldDirty: true },
                      )
                    }
                  />
                  <span className="text-sm">{aFormatoOracion(tipo.nombre)}</span>
                </div>
              </FormField>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">No hay tipos de retención activos.</p>
        )}
        <div className="mt-4 flex flex-col gap-2">
          <h4 className="text-sm font-semibold">Vista previa de retenciones</h4>
          {previa.isError ? (
            <InfoPanel title="Aviso de la vista previa" tone="warning">
              {mensajeErrorCompra(previa.error)}
            </InfoPanel>
          ) : previa.data && previa.data.retenciones.length > 0 ? (
            <ul className="flex flex-col gap-1 text-sm">
              {previa.data.retenciones.map((ret) => (
                <li key={ret.tipoRetencionId} className="flex justify-between gap-4">
                  <span>{`${ret.tipo ?? ""} · ${ret.porcentaje}%`}</span>
                  <span className="tabular-nums">{`Base ${formatearDinero(ret.baseImponible)} · retenido ${formatearDinero(ret.valorRetenido)}`}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">Sin retenciones seleccionadas.</p>
          )}
        </div>
      </SectionCard>

      <SectionCard title="Cronograma de cuotas" dense>
        {previa.data && previa.data.cronograma.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold"># CUOTA</th>
                  <th className="px-2 py-2 font-semibold">VENCE</th>
                  <th className="px-2 py-2 text-right font-semibold">MONTO</th>
                  <th className="px-2 py-2 text-right font-semibold">RETENCIÓN</th>
                  <th className="px-2 py-2 text-right font-semibold">SALDO</th>
                </tr>
              </thead>
              <tbody>
                {previa.data.cronograma.map((cuota) => (
                  <tr key={cuota.numeroCuota} className="border-b border-border/60">
                    <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.retencion)}</td>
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
          <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-5">
            <div><dt className="text-muted-foreground">Subtotal</dt><dd className="tabular-nums">{formatearDinero(previa.data.totales.subtotal)}</dd></div>
            <div><dt className="text-muted-foreground">I.V.A.</dt><dd className="tabular-nums">{formatearDinero(previa.data.totales.iva)}</dd></div>
            <div><dt className="text-muted-foreground">Total</dt><dd className="tabular-nums">{formatearDinero(previa.data.totales.total)}</dd></div>
            <div><dt className="text-muted-foreground">Retención</dt><dd className="tabular-nums">{formatearDinero(totalRetenido)}</dd></div>
            <div><dt className="text-muted-foreground">Neto a pagar</dt><dd className="font-semibold tabular-nums">{formatearDinero(netoPorPagar ?? 0)}</dd></div>
          </dl>
        ) : null}
      </SectionCard>
    </form>
  );
}
