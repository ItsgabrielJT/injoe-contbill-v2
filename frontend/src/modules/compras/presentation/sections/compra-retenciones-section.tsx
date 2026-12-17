"use client";

import { PercentIcon, PlusIcon } from "lucide-react";
import { useState } from "react";
import type { UseFormReturn } from "react-hook-form";
import { AppButton } from "@/shared/components/app-button";
import { fieldControlClass } from "@/shared/components/field-styles";
import { SectionCard } from "@/shared/components/section-card";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Input } from "@/shared/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/components/ui/table";
import type { TipoRetencionCompra } from "../../domain/entities";
import { calcularRetencion, tipoRetencionKind, type BasesRetencion } from "../../domain/retentions";
import { formatMoneyCompra, formatAmountCompra } from "../format";
import { filaRetencionDesdeTipo, type CompraFormValues } from "../forms/form-values";

export interface CompraRetencionesSectionProps {
  form: UseFormReturn<CompraFormValues>;
  /** Catálogo de tipos de retención activos. */
  tiposRetencion: TipoRetencionCompra[];
  /** Bases de la compra: RENTA = subtotal sin impuestos, IVA = IVA total. */
  bases: BasesRetencion;
}

interface FilaVista {
  tipoRetencionId: number;
  tipo: string;
  codigoSri: string;
  nombre: string;
  porcentaje: number;
  aplica: boolean;
  base: number;
  valor: number;
  indice: number;
}

/** Retenciones de la compra (solo si la empresa es agente): APLICA, TIPO, CÓDIGO, CONCEPTO, BASE, %, VALOR y total retenido. */
export function CompraRetencionesSection({ form, tiposRetencion, bases }: Readonly<CompraRetencionesSectionProps>) {
  const { setValue, watch } = form;
  const filas = watch("retenciones");
  const [agregando, setAgregando] = useState(false);
  const [busqueda, setBusqueda] = useState("");

  const vistas: FilaVista[] = filas.map((fila, indice) => {
    const { base, valor } = calcularRetencion(tipoRetencionKind(fila.tipo), fila.porcentaje, bases);
    return { ...fila, base, valor, indice };
  });

  const totalRetenido = vistas.filter((fila) => fila.aplica).reduce((suma, fila) => suma + fila.valor, 0);

  const termino = busqueda.trim().toLowerCase();
  const disponibles = tiposRetencion
    .filter((tipo) => !filas.some((fila) => fila.tipoRetencionId === tipo.id))
    .filter((tipo) => termino === "" || `${tipo.tipo} ${tipo.codigoSri} ${tipo.nombre}`.toLowerCase().includes(termino));

  function cambiarAplica(indice: number, aplica: boolean) {
    setValue(`retenciones.${indice}.aplica`, aplica, { shouldDirty: true });
  }

  function agregar(tipo: TipoRetencionCompra) {
    setValue("retenciones", [...filas, filaRetencionDesdeTipo(tipo, true)], { shouldDirty: true });
    setBusqueda("");
    setAgregando(false);
  }

  return (
    <SectionCard
      dense
      title="Retenciones"
      icon={PercentIcon}
      actions={
        <AppButton type="button" variant="outline" size="sm" leftIcon={<PlusIcon aria-hidden="true" />} onClick={() => setAgregando((actual) => !actual)}>
          Agregar retención
        </AppButton>
      }
    >
      <div className="flex flex-col gap-3">
        {agregando ? (
          <div className="flex flex-col gap-2 rounded-xl border border-dashed border-border bg-muted/30 p-3">
            <Input
              id="compra-retencion-buscar"
              type="search"
              autoComplete="off"
              maxLength={100}
              value={busqueda}
              placeholder="Buscar tipo de retención…"
              aria-label="Buscar tipo de retención"
              onChange={(evento) => setBusqueda(evento.target.value)}
              className={fieldControlClass}
            />
            <ul aria-label="Resultados de retención" className="max-h-48 overflow-y-auto rounded-xl border border-border bg-white">
              {disponibles.length === 0 ? <li className="px-3 py-2 text-xs text-muted-foreground">Sin resultados</li> : null}
              {disponibles.map((tipo) => (
                <li key={tipo.id}>
                  <button
                    type="button"
                    onClick={() => agregar(tipo)}
                    className="flex w-full flex-col gap-0.5 px-3 py-2 text-left hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
                  >
                    <span className="text-sm font-medium">{`${tipo.tipo} · ${tipo.codigoSri} · ${tipo.nombre}`}</span>
                    <span className="text-xs text-muted-foreground tabular-nums">{`${tipo.porcentaje} %`}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="overflow-x-auto rounded-xl border border-border">
          <Table className="min-w-[720px]">
            <TableHeader>
              <TableRow className="bg-muted/60 text-xs text-muted-foreground">
                <TableHead className="w-[6rem]">APLICA</TableHead>
                <TableHead className="w-[6rem]">TIPO</TableHead>
                <TableHead className="w-[8rem]">CÓDIGO</TableHead>
                <TableHead>CONCEPTO</TableHead>
                <TableHead className="text-right">BASE</TableHead>
                <TableHead className="w-[6rem] text-right">%</TableHead>
                <TableHead className="text-right">VALOR</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {vistas.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} className="py-6 text-center text-sm text-muted-foreground">
                    El proveedor no tiene retenciones asignadas. Agrega una si aplica.
                  </TableCell>
                </TableRow>
              ) : null}

              {vistas.map((fila) => (
                <TableRow key={`${fila.tipoRetencionId}-${fila.indice}`} className="align-top">
                  <TableCell>
                    <Checkbox
                      aria-label={`Aplicar retención ${fila.codigoSri || fila.nombre}`}
                      checked={fila.aplica}
                      onCheckedChange={(marcado: boolean) => cambiarAplica(fila.indice, marcado)}
                    />
                  </TableCell>
                  <TableCell className="text-sm">{tipoRetencionKind(fila.tipo)}</TableCell>
                  <TableCell className="text-sm tabular-nums">{fila.codigoSri || "—"}</TableCell>
                  <TableCell className="whitespace-normal text-sm">{fila.nombre}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatAmountCompra(fila.base)}</TableCell>
                  <TableCell className="text-right tabular-nums">{fila.porcentaje}</TableCell>
                  <TableCell className="text-right font-medium tabular-nums">{formatAmountCompra(fila.valor)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>

        <div className="flex items-center justify-end gap-3 rounded-xl bg-brand-petroleum/10 px-4 py-3">
          <span className="text-sm font-semibold tracking-wider text-brand-ink uppercase">Total retenido</span>
          <span className="font-heading text-base font-semibold tabular-nums text-brand-ink">{formatMoneyCompra(totalRetenido)}</span>
        </div>
      </div>
    </SectionCard>
  );
}
