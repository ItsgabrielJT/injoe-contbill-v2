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
  numero: z.string().trim().min(1, "EL NÚMERO DE LA N/C ES OBLIGATORIO").max(40, "MÁXIMO 40 CARACTERES"),
  compraId: z.number().nullable().refine((valor) => Boolean(valor), "SELECCIONE UNA COMPRA PROCESADA"),
  compraNumero: z.string(),
  proveedorNombre: z.string(),
  fechaEmision: z.string().regex(PATRON_FECHA, "LA FECHA DE EMISIÓN ES OBLIGATORIA"),
  tipo: z.enum(["VALORADA", "DEVOLUCION"]),
  motivoCodigo: z.string().max(10, "MÁXIMO 10 CARACTERES"),
  motivo: z.string().max(255, "MÁXIMO 255 CARACTERES"),
  observacion: z.string().max(1000, "MÁXIMO 1000 CARACTERES"),
  numeroAutorizacion: z.string().max(60, "MÁXIMO 60 CARACTERES"),
  claveAcceso: z.string().max(60, "MÁXIMO 60 CARACTERES"),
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
      setErrorLineas("INDIQUE LA CANTIDAD A ACREDITAR EN AL MENOS UN ÍTEM");
      return null;
    }
    for (const linea of seleccionadas) {
      const item = items.find((candidato) => candidato.id === linea.compraItemId);
      if (!item) {
        setErrorLineas("UNA LÍNEA NO PERTENECE A LA COMPRA");
        return null;
      }
      if (!PATRON_DECIMAL.test(linea.cantidad) || Number(linea.cantidad) <= 0) {
        setErrorLineas(`LA CANTIDAD DE ${item.descripcion} DEBE SER MAYOR QUE CERO`);
        return null;
      }
      const tope = topeDisponible(item, compra.data?.id ?? 0, detalle);
      if (Number(linea.cantidad) > tope) {
        setErrorLineas(`LA CANTIDAD DE ${item.descripcion} NO PUEDE SUPERAR LO DISPONIBLE (${formatearNumero(tope)})`);
        return null;
      }
      if (valores.tipo === "DEVOLUCION" && item.productoId !== null && linea.bodegaId === null) {
        setErrorLineas(`SELECCIONE LA BODEGA DE ${item.descripcion}`);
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
      <SectionCard title="DATOS DE LA NOTA DE CRÉDITO">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <TextField id="nc-numero" label="NÚM. N/C PROVEEDOR" required uppercase maxLength={40} error={errores.numero?.message} {...register("numero")} />
          <FormField label="COMPRA PROCESADA" htmlFor="nc-compra" required error={errores.compraId?.message}>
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
                  placeholder="BUSCAR COMPRA (3+ CARACTERES)…"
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
          <FormField label="PROVEEDOR" htmlFor="nc-proveedor">
            <p id="nc-proveedor" className="flex h-10 items-center text-sm uppercase">
              {proveedorNombre || "—"}
            </p>
          </FormField>
          <FormField label="FECHA EMISIÓN" htmlFor="nc-emision" required error={errores.fechaEmision?.message}>
            <input id="nc-emision" type="date" className="h-10 rounded-md border border-input bg-background px-3 text-sm" {...register("fechaEmision")} />
          </FormField>
          <FormField label="TIPO N/C" htmlFor="nc-tipo" required error={errores.tipo?.message}>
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
          <TextField id="nc-motivo-codigo" label="CÓDIGO DE MOTIVO" uppercase maxLength={10} error={errores.motivoCodigo?.message} {...register("motivoCodigo")} />
          <TextField id="nc-motivo" label="MOTIVO" uppercase maxLength={255} error={errores.motivo?.message} {...register("motivo")} />
          <TextField id="nc-autorizacion" label="NÚM. AUTORIZACIÓN" uppercase maxLength={60} error={errores.numeroAutorizacion?.message} {...register("numeroAutorizacion")} />
          <TextField id="nc-clave" label="CLAVE DE ACCESO" uppercase maxLength={60} error={errores.claveAcceso?.message} {...register("claveAcceso")} />
          <div className="sm:col-span-2 lg:col-span-3">
            <TextareaField id="nc-observacion" label="OBSERVACIÓN" uppercase rows={2} maxLength={1000} error={errores.observacion?.message} {...register("observacion")} />
          </div>
        </div>
      </SectionCard>

      <SectionCard title="ÍTEMS A ACREDITAR" required>
        {compraId === null ? (
          <p className="text-sm text-muted-foreground">SELECCIONE UNA COMPRA PROCESADA PARA VER SUS ÍTEMS.</p>
        ) : compra.isPending ? (
          <p className="text-sm text-muted-foreground">CARGANDO ÍTEMS DE LA COMPRA…</p>
        ) : compra.isError ? (
          <InfoPanel title="NO SE PUDO CARGAR LA COMPRA" tone="warning">
            INTÉNTELO DE NUEVO.
          </InfoPanel>
        ) : compra.data && compra.data.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">LA COMPRA NO TIENE ÍTEMS.</p>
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
                              placeholder="SELECCIONE BODEGA"
                              onChange={(valor) => actualizarLinea(item.id, { bodegaId: valor })}
                            />
                          ) : (
                            <span className="text-muted-foreground">NO INVENTARIABLE</span>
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
          <p className="mt-3 text-xs text-muted-foreground">LA DEVOLUCIÓN REINGRESA LOS PRODUCTOS A LA BODEGA ELEGIDA AL PROCESAR.</p>
        ) : null}
      </SectionCard>
    </form>
  );
}
