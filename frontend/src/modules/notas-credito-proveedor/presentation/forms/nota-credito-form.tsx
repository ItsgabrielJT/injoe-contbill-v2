"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { InfoPanel } from "@/shared/components/info-panel";
import { MoneyInput } from "@/shared/components/money-input";
import { SectionCard } from "@/shared/components/section-card";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { formatearNumero } from "@/shared/lib/formato";
import type { CompraOpcionNc, DetalleNc, ItemCompraNc, LineaNcInput, NotaCreditoInput } from "../../domain/entities";
import { NOTAS_CREDITO_KEY } from "../../domain/query-keys";
import { TIPO_NC_OPCIONES } from "../../domain/status";
import { notasCreditoProveedorApi } from "../../infrastructure/notas-credito-proveedor-api";
import { useCompraNc } from "../hooks/use-notas-credito";

const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const PATRON_DECIMAL = /^\d+(\.\d{1,2})?$/;

const esquema = z.object({
  numero: z.string().trim().min(1, "El número de la N/C es obligatorio").max(40, "Máximo 40 caracteres"),
  compraId: z.number().nullable().refine((valor) => Boolean(valor), "Seleccione una compra procesada"),
  compraNumero: z.string(),
  proveedorNombre: z.string(),
  fechaEmision: z.string().regex(PATRON_FECHA, "La fecha de emisión es obligatoria"),
  tipo: z.enum(["VALORADA", "DEVOLUCION"]),
  motivoCodigo: z.string().max(10, "Máximo 10 caracteres"),
  motivo: z.string().max(255, "Máximo 255 caracteres"),
  observacion: z.string().max(1000, "Máximo 1000 caracteres"),
  numeroAutorizacion: z.string().max(60, "Máximo 60 caracteres"),
  claveAcceso: z.string().max(60, "Máximo 60 caracteres"),
});

type Valores = z.infer<typeof esquema>;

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

function valoresIniciales(detalle: DetalleNc | null, compraInicial: CompraOpcionNc | null): Valores {
  if (detalle) {
    return {
      numero: detalle.numero,
      compraId: detalle.compra.id,
      compraNumero: detalle.compra.numero ?? "",
      proveedorNombre: detalle.proveedor.nombre,
      fechaEmision: detalle.fechaEmision,
      tipo: detalle.tipo,
      motivoCodigo: detalle.motivoCodigo ?? "",
      motivo: detalle.motivo ?? "",
      observacion: detalle.observacion ?? "",
      numeroAutorizacion: detalle.numeroAutorizacion ?? "",
      claveAcceso: detalle.claveAcceso ?? "",
    };
  }
  return {
    numero: "",
    compraId: compraInicial?.id ?? null,
    compraNumero: compraInicial?.numero ?? "",
    proveedorNombre: compraInicial?.proveedorNombre ?? "",
    fechaEmision: hoyLocal(),
    tipo: "VALORADA",
    motivoCodigo: "",
    motivo: "",
    observacion: "",
    numeroAutorizacion: "",
    claveAcceso: "",
  };
}

/**
 * Cantidad disponible para acreditar: comprada menos devuelta. Si la nota ya existe para esta compra,
 * su propia cantidad se suma de vuelta para que la edición no se bloquee a sí misma.
 */
function topeDisponible(item: ItemCompraNc, compraId: number, detalle: DetalleNc | null): number {
  const devuelta = item.cantidadDevuelta ?? 0;
  const propia = detalle && detalle.compra.id === compraId ? (detalle.items.find((linea) => linea.compraItemId === item.id)?.cantidad ?? 0) : 0;
  return item.cantidad - devuelta + propia;
}

/** Líneas iniciales de una compra: si la nota ya existe para esa compra, trae sus cantidades y bodegas. */
function lineasIniciales(
  compra: { id: number; items: { id: number; bodegaId: number | null }[] },
  detalle: DetalleNc | null,
): LineaNcInput[] {
  const previas = detalle && detalle.compra.id === compra.id ? detalle.items : [];
  return compra.items.map((item) => {
    const previa = previas.find((linea) => linea.compraItemId === item.id);
    return {
      compraItemId: item.id,
      cantidad: previa ? String(previa.cantidad) : "",
      bodegaId: previa?.bodegaId ?? item.bodegaId ?? null,
    };
  });
}

interface NotaCreditoFormProps {
  formId: string;
  detalle: DetalleNc | null;
  /** Compra preseleccionada (p. ej. desde el drawer de compra). */
  compraInicial?: CompraOpcionNc | null;
  onSubmit: (input: NotaCreditoInput) => void;
}

/**
 * Formulario de borrador de nota de crédito de proveedor: elige una compra PROCESADA, el tipo y las líneas
 * a acreditar. El tope por línea es la cantidad comprada; el backend descuenta lo ya devuelto.
 */
export function NotaCreditoForm({ formId, detalle, compraInicial = null, onSubmit }: Readonly<NotaCreditoFormProps>) {
  const { register, control, handleSubmit, setValue, formState } = useForm<Valores>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciales(detalle, compraInicial),
  });
  const errores = formState.errors;
  const compraId = useWatch({ control, name: "compraId" });
  const tipo = useWatch({ control, name: "tipo" });
  const proveedorNombre = useWatch({ control, name: "proveedorNombre" });
  const compraNumero = useWatch({ control, name: "compraNumero" });

  const compra = useCompraNc(compraId);
  const bodegas = useQuery({
    queryKey: [NOTAS_CREDITO_KEY, "catalogo", "bodegas"],
    queryFn: () => notasCreditoProveedorApi.listarBodegas(),
  });

  const [lineas, setLineas] = useState<LineaNcInput[]>([]);
  const [lineasDeCompra, setLineasDeCompra] = useState<number | null>(null);
  const [errorLineas, setErrorLineas] = useState<string | null>(null);

  // Al cargar otra compra se reinician las líneas con sus datos (o con los de la nota, si es la misma compra).
  useEffect(() => {
    const datos = compra.data;
    if (!datos || datos.id === lineasDeCompra) return;
    setLineas(lineasIniciales(datos, detalle));
    setLineasDeCompra(datos.id);
  }, [compra.data, lineasDeCompra, detalle]);

  function actualizarLinea(compraItemId: number, cambios: Partial<LineaNcInput>) {
    setLineas((actuales) => actuales.map((linea) => (linea.compraItemId === compraItemId ? { ...linea, ...cambios } : linea)));
  }

  function validarLineas(valores: Valores): LineaNcInput[] | null {
    const items = compra.data?.items ?? [];
    const seleccionadas = lineas.filter((linea) => linea.cantidad !== "");
    if (seleccionadas.length === 0) {
      setErrorLineas("Indique la cantidad a acreditar en al menos un ítem");
      return null;
    }
    for (const linea of seleccionadas) {
      const item = items.find((candidato) => candidato.id === linea.compraItemId);
      if (!item) {
        setErrorLineas("Una línea no pertenece a la compra");
        return null;
      }
      if (!PATRON_DECIMAL.test(linea.cantidad) || Number(linea.cantidad) <= 0) {
        setErrorLineas(`La cantidad de ${item.descripcion} debe ser mayor que cero`);
        return null;
      }
      const tope = topeDisponible(item, compra.data?.id ?? 0, detalle);
      if (Number(linea.cantidad) > tope) {
        setErrorLineas(`La cantidad de ${item.descripcion} no puede superar lo disponible (${formatearNumero(tope)})`);
        return null;
      }
      if (valores.tipo === "DEVOLUCION" && item.productoId !== null && linea.bodegaId === null) {
        setErrorLineas(`Seleccione la bodega de ${item.descripcion}`);
        return null;
      }
    }
    setErrorLineas(null);
    return seleccionadas;
  }

  function enviar(valores: Valores) {
    const seleccionadas = validarLineas(valores);
    if (!seleccionadas || valores.compraId === null) return;
    onSubmit({
      numero: mayus(valores.numero),
      compraId: valores.compraId,
      fechaEmision: valores.fechaEmision,
      tipo: valores.tipo,
      motivoCodigo: opcionalTexto(valores.motivoCodigo),
      motivo: opcionalTexto(valores.motivo),
      observacion: opcionalTexto(valores.observacion),
      numeroAutorizacion: opcionalTexto(valores.numeroAutorizacion),
      claveAcceso: opcionalTexto(valores.claveAcceso),
      lineas: seleccionadas,
    });
  }

  const opcionesBodega = (bodegas.data ?? []).map((bodega) => ({ value: bodega.id, label: bodega.nombre }));
  const etiquetaCompra = compraNumero ? `${compraNumero} · ${proveedorNombre}` : null;

  return (
    <form id={formId} noValidate className="flex flex-col gap-4" onSubmit={handleSubmit(enviar)}>
      <SectionCard title="Datos de la nota de crédito">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <TextField id="nc-numero" label="Núm. N/C proveedor" required uppercase maxLength={40} error={errores.numero?.message} {...register("numero")} />
          <FormField label="Compra procesada" htmlFor="nc-compra" required error={errores.compraId?.message}>
            <Controller
              control={control}
              name="compraId"
              render={({ field }) => (
                <AsyncSelect<CompraOpcionNc>
                  id="nc-compra"
                  value={field.value}
                  selectedLabel={etiquetaCompra}
                  uppercase
                  fetcher={(search) => notasCreditoProveedorApi.buscarComprasProcesadas(search)}
                  getValue={(compraOpcion) => compraOpcion.id}
                  getLabel={(compraOpcion) => `${compraOpcion.numero} · ${compraOpcion.proveedorNombre}`}
                  queryKey={[NOTAS_CREDITO_KEY, "compras-formulario"]}
                  placeholder="Buscar compra (3+ caracteres)…"
                  ariaInvalid={Boolean(errores.compraId)}
                  onChange={(compraOpcion) => {
                    field.onChange(compraOpcion?.id ?? null);
                    setValue("compraNumero", compraOpcion?.numero ?? "");
                    setValue("proveedorNombre", compraOpcion?.proveedorNombre ?? "");
                    setLineas([]);
                    setLineasDeCompra(null);
                  }}
                />
              )}
            />
          </FormField>
          <FormField label="Proveedor" htmlFor="nc-proveedor">
            <p id="nc-proveedor" className="flex h-10 items-center text-sm uppercase">
              {proveedorNombre || "—"}
            </p>
          </FormField>
          <FormField label="Fecha emisión" htmlFor="nc-emision" required error={errores.fechaEmision?.message}>
            <input id="nc-emision" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaEmision")} />
          </FormField>
          <FormField label="Tipo N/C" htmlFor="nc-tipo" required error={errores.tipo?.message}>
            <Controller
              control={control}
              name="tipo"
              render={({ field }) => (
                <SimpleSelect
                  id="nc-tipo"
                  options={TIPO_NC_OPCIONES.map((o) => ({ value: o.value, label: o.label }))}
                  value={field.value}
                  onChange={(valor) => {
                    if (valor) field.onChange(valor);
                  }}
                />
              )}
            />
          </FormField>
          <TextField id="nc-motivo-codigo" label="Código de motivo" uppercase maxLength={10} error={errores.motivoCodigo?.message} {...register("motivoCodigo")} />
          <TextField id="nc-motivo" label="Motivo" uppercase maxLength={255} error={errores.motivo?.message} {...register("motivo")} />
          <TextField id="nc-autorizacion" label="Núm. autorización" uppercase maxLength={60} error={errores.numeroAutorizacion?.message} {...register("numeroAutorizacion")} />
          <TextField id="nc-clave" label="Clave de acceso" uppercase maxLength={60} error={errores.claveAcceso?.message} {...register("claveAcceso")} />
          <div className="sm:col-span-2 lg:col-span-3">
            <TextareaField id="nc-observacion" label="Observación" uppercase rows={2} maxLength={1000} error={errores.observacion?.message} {...register("observacion")} />
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Ítems a acreditar" required>
        {compraId === null ? (
          <p className="text-sm text-muted-foreground">Seleccione una compra procesada para ver sus ítems.</p>
        ) : compra.isPending ? (
          <p className="text-sm text-muted-foreground">Cargando ítems de la compra…</p>
        ) : compra.isError ? (
          <InfoPanel title="No se pudo cargar la compra" tone="warning">
            Inténtelo de nuevo.
          </InfoPanel>
        ) : compra.data && compra.data.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">La compra no tiene ítems.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold">DESCRIPCIÓN</th>
                  <th className="px-2 py-2 text-right font-semibold">COMPRADA</th>
                  <th className="px-2 py-2 text-right font-semibold">DISPONIBLE</th>
                  <th className="px-2 py-2 text-right font-semibold">PRECIO</th>
                  {tipo === "DEVOLUCION" ? <th className="px-2 py-2 font-semibold">BODEGA</th> : null}
                  <th className="px-2 py-2 font-semibold">ACREDITAR</th>
                </tr>
              </thead>
              <tbody>
                {(compra.data?.items ?? []).map((item) => {
                  const linea = lineas.find((candidato) => candidato.compraItemId === item.id);
                  return (
                    <tr key={item.id} className="border-b border-border/60">
                      <td className="px-2 py-2">{item.descripcion}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(item.cantidad)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(topeDisponible(item, compra.data?.id ?? 0, detalle))}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(item.precioUnitario)}</td>
                      {tipo === "DEVOLUCION" ? (
                        <td className="px-2 py-2 min-w-48">
                          {item.productoId !== null ? (
                            <SimpleSelect
                              id={`nc-item-bodega-${item.id}`}
                              options={opcionesBodega}
                              value={linea?.bodegaId ?? null}
                              placeholder="Seleccione bodega"
                              onChange={(valor) => actualizarLinea(item.id, { bodegaId: valor })}
                            />
                          ) : (
                            <span className="text-muted-foreground">No inventariable</span>
                          )}
                        </td>
                      ) : null}
                      <td className="px-2 py-2 min-w-32">
                        <MoneyInput
                          id={`nc-item-cantidad-${item.id}`}
                          value={linea?.cantidad ?? ""}
                          onChange={(valor) => actualizarLinea(item.id, { cantidad: valor })}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {errorLineas ? <p className="mt-3 text-sm text-destructive">{errorLineas}</p> : null}
        {tipo === "DEVOLUCION" ? (
          <p className="mt-3 text-xs text-muted-foreground">La devolución reingresa los productos a la bodega elegida al procesar.</p>
        ) : null}
      </SectionCard>
    </form>
  );
}
