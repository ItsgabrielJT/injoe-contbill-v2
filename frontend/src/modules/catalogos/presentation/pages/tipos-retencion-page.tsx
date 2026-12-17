"use client";

import { Suspense } from "react";
import { PageHeader } from "@/shared/components/page-header";
import { formatearPorcentaje } from "@/shared/lib/formato";
import type { TipoRetencion, TipoRetencionInput } from "@/modules/catalogos/domain/entities";
import { tiposRetencionApi } from "@/modules/catalogos/infrastructure/catalogos-api";
import { AgenteRetencionSwitch } from "../components/agente-retencion-switch";
import { CatalogoPanel } from "../components/catalogo-panel";
import { columnaCatalogo, columnaEstado } from "../components/columna-catalogo";
import { TipoRetencionForm } from "../forms/tipo-retencion-form";

const COLUMNAS = [
  columnaCatalogo<TipoRetencion>("tipo", "TIPO", (registro) => registro.tipo),
  columnaCatalogo<TipoRetencion>("codigo_sri", "CÓDIGO SRI", (registro) => registro.codigoSri),
  columnaCatalogo<TipoRetencion>("nombre", "NOMBRE", (registro) => registro.nombre),
  columnaCatalogo<TipoRetencion>("porcentaje", "PORCENTAJE", (registro) => registro.porcentaje, (registro) => formatearPorcentaje(registro.porcentaje)),
  columnaEstado<TipoRetencion>(),
];

const CAMPOS_FILTRO = [
  {
    key: "tipo",
    label: "TIPO",
    type: "enum" as const,
    options: [
      { value: "RENTA", label: "RENTA" },
      { value: "IVA", label: "IVA" },
    ],
  },
  { key: "codigo_sri", label: "CÓDIGO SRI", type: "text" as const },
  { key: "nombre", label: "NOMBRE", type: "text" as const },
  { key: "porcentaje", label: "PORCENTAJE", type: "number" as const },
];

/** Página de TIPOS DE RETENCIÓN, con el interruptor de empresa agente de retención arriba. */
export function TiposRetencionPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="TIPOS DE RETENCIÓN" description="RETENCIONES DE RENTA E IVA CON SU CÓDIGO SRI Y PORCENTAJE." />
      <AgenteRetencionSwitch />
      <Suspense fallback={null}>
        <CatalogoPanel<TipoRetencion, TipoRetencionInput>
          tableId="catalogos-tipos-retencion"
          etiqueta="TIPO DE RETENCIÓN"
          recurso={tiposRetencionApi}
          columnas={COLUMNAS}
          camposFiltro={CAMPOS_FILTRO}
          campos={(registro) => [
            { etiqueta: "TIPO", valor: registro.tipo },
            { etiqueta: "CÓDIGO SRI", valor: registro.codigoSri },
            { etiqueta: "PORCENTAJE", valor: formatearPorcentaje(registro.porcentaje) },
            { etiqueta: "NOMBRE", valor: registro.nombre },
          ]}
          nombreRegistro={(registro) => registro.nombre}
          formulario={(props) => <TipoRetencionForm {...props} />}
        />
      </Suspense>
    </div>
  );
}
