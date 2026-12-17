"use client";

import { Trash2Icon } from "lucide-react";
import { Controller, useFieldArray, type UseFormReturn } from "react-hook-form";
import { fieldControlClass } from "@/shared/components/field-styles";
import { SimpleSelect } from "@/shared/components/simple-select";
import { Input } from "@/shared/components/ui/input";
import { AppButton } from "@/shared/components/app-button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/components/ui/table";
import { TIPO_IMPUESTO_OPCIONES } from "../../domain/status";
import type { OpcionCatalogo } from "../../domain/entities";
import { calcularLinea } from "../../domain/calculations";
import { formatAmountCompra } from "../format";
import { CompraItemAddRow } from "./compra-item-add-row";
import {
  aceptarDecimal,
  LIMITE_CANTIDAD,
  numeroDeTexto,
  LIMITE_DESCUENTO,
  LIMITE_PRECIO,
  type CompraFormValues,
  type CompraItemValues,
} from "./form-values";

export interface CompraLinesFieldsProps {
  form: UseFormReturn<CompraFormValues>;
  proveedorId: number | null;
  bodegas: OpcionCatalogo[];
}

/** Detalle de ítems: fila de alta y tabla de líneas con cantidad, precio, descuento, tarifa y totales. */
export function CompraLinesFields({ form, proveedorId, bodegas }: Readonly<CompraLinesFieldsProps>) {
  const { control, watch, formState } = form;
  const { fields, append, remove } = useFieldArray({ control, name: "items" });
  const items = watch("items");
  const bodegaId = watch("bodegaId");
  const mensajeItems = formState.errors.items?.root?.message ?? formState.errors.items?.message;

  function nombreBodega(id: number | null): string | null {
    if (id === null) return null;
    return bodegas.find((bodega) => bodega.id === id)?.nombre ?? null;
  }

  function agregarItem(item: CompraItemValues) {
    append(item);
  }

  return (
    <div className="flex flex-col gap-3">
      <CompraItemAddRow proveedorId={proveedorId} bodegaId={bodegaId} onAgregar={agregarItem} />

      <div className="overflow-x-auto rounded-xl border border-border">
        <Table className="min-w-[960px]">
          <TableHeader>
            <TableRow className="bg-muted/60 text-xs text-muted-foreground">
              <TableHead className="w-[26%]">DESCRIPCIÓN / BODEGA</TableHead>
              <TableHead className="w-[8%] text-right">CANT.</TableHead>
              <TableHead className="w-[11%]">P. UNIT.</TableHead>
              <TableHead className="w-[7%] text-right">% DESC</TableHead>
              <TableHead className="w-[13%]">TARIFA</TableHead>
              <TableHead className="text-right">SUBTOTAL</TableHead>
              <TableHead className="text-right">IVA</TableHead>
              <TableHead className="text-right">ICE</TableHead>
              <TableHead className="text-right">TOTAL</TableHead>
              <TableHead className="w-[5rem] text-right">
                <span className="sr-only">ACCIONES</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {fields.length === 0 ? (
              <TableRow>
                <TableCell colSpan={10} className="py-6 text-center text-sm text-muted-foreground">
                  Agrega al menos un producto o servicio.
                </TableCell>
              </TableRow>
            ) : null}

            {fields.map((campo, indice) => {
              const linea = items?.[indice];
              if (!linea) return null;
              const calculo = calcularLinea({
                cantidad: numeroDeTexto(linea.cantidad) ?? 0,
                precioUnitario: numeroDeTexto(linea.precioUnitario) ?? 0,
                descuentoPorcentaje: numeroDeTexto(linea.descuentoPorcentaje) ?? 0,
                tipoImpuesto: linea.tipoImpuesto,
              });
              const errorLinea = formState.errors.items?.[indice];
              const bodegaLinea = nombreBodega(linea.bodegaId);
              const tipoLinea = linea.servicioId !== null ? "Servicio" : linea.codigo !== "" ? linea.codigo : "Producto";

              return (
                <TableRow key={campo.id} className="align-top">
                  <TableCell className="whitespace-normal">
                    <p className="text-sm font-medium">{linea.nombre}</p>
                    <p className="text-xs text-muted-foreground">
                      {tipoLinea}
                      {bodegaLinea ? ` · Bodega: ${bodegaLinea}` : ""}
                    </p>
                    {errorLinea?.nombre?.message ? <p className="text-xs text-destructive">{errorLinea.nombre.message}</p> : null}
                  </TableCell>

                  <TableCell>
                    <Controller
                      control={control}
                      name={`items.${indice}.cantidad`}
                      render={({ field }) => (
                        <Input
                          aria-label={`Cantidad ítem ${indice + 1}`}
                          aria-invalid={errorLinea?.cantidad ? true : undefined}
                          inputMode="decimal"
                          className={`${fieldControlClass} text-right`}
                          value={field.value}
                          onChange={(evento) => field.onChange(aceptarDecimal(evento.target.value, field.value, LIMITE_CANTIDAD))}
                        />
                      )}
                    />
                    {errorLinea?.cantidad ? <p className="mt-1 text-xs text-destructive">{errorLinea.cantidad.message}</p> : null}
                  </TableCell>

                  <TableCell>
                    <Controller
                      control={control}
                      name={`items.${indice}.precioUnitario`}
                      render={({ field }) => (
                        <Input
                          aria-label={`Precio unitario ítem ${indice + 1}`}
                          aria-invalid={errorLinea?.precioUnitario ? true : undefined}
                          inputMode="decimal"
                          className={fieldControlClass}
                          value={field.value}
                          onChange={(evento) => field.onChange(aceptarDecimal(evento.target.value, field.value, LIMITE_PRECIO))}
                        />
                      )}
                    />
                    {errorLinea?.precioUnitario ? <p className="mt-1 text-xs text-destructive">{errorLinea.precioUnitario.message}</p> : null}
                  </TableCell>

                  <TableCell>
                    <Controller
                      control={control}
                      name={`items.${indice}.descuentoPorcentaje`}
                      render={({ field }) => (
                        <Input
                          aria-label={`Descuento ítem ${indice + 1}`}
                          aria-invalid={errorLinea?.descuentoPorcentaje ? true : undefined}
                          inputMode="decimal"
                          className={`${fieldControlClass} text-right`}
                          value={field.value}
                          onChange={(evento) => field.onChange(aceptarDecimal(evento.target.value, field.value, LIMITE_DESCUENTO))}
                        />
                      )}
                    />
                    {errorLinea?.descuentoPorcentaje ? (
                      <p className="mt-1 text-xs text-destructive">{errorLinea.descuentoPorcentaje.message}</p>
                    ) : null}
                  </TableCell>

                  <TableCell>
                    <Controller
                      control={control}
                      name={`items.${indice}.tipoImpuesto`}
                      render={({ field }) => (
                        <SimpleSelect
                          id={`compra-linea-tarifa-${indice}`}
                          options={TIPO_IMPUESTO_OPCIONES.map((opcion) => ({ value: opcion.value, label: opcion.label }))}
                          value={field.value}
                          placeholder="Tarifa"
                          onChange={(valor) => {
                            if (valor) field.onChange(valor);
                          }}
                        />
                      )}
                    />
                  </TableCell>

                  <TableCell className="text-right tabular-nums">{formatAmountCompra(calculo.subtotal)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatAmountCompra(calculo.iva)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatAmountCompra(calculo.ice)}</TableCell>
                  <TableCell className="text-right font-medium tabular-nums">{formatAmountCompra(calculo.total)}</TableCell>

                  <TableCell>
                    <div className="flex items-center justify-end">
                      <AppButton
                        type="button"
                        variant="ghost"
                        size="sm"
                        aria-label={`Quitar ítem ${indice + 1}`}
                        title="Quitar"
                        className="size-8 px-0 text-destructive hover:bg-destructive/10 hover:text-destructive"
                        onClick={() => remove(indice)}
                      >
                        <Trash2Icon aria-hidden="true" />
                      </AppButton>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {mensajeItems ? <p className="text-xs text-destructive">{mensajeItems}</p> : null}
    </div>
  );
}
