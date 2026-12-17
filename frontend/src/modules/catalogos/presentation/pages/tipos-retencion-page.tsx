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
    label: "Tipo",
    type: "enum" as const,
    options: [
      { value: "RENTA", label: "Renta" },
      { value: "IVA", label: "IVA" },
    ],
  },
  { key: "codigo_sri", label: "Código SRI", type: "text" as const },
  { key: "nombre", label: "Nombre", type: "text" as const },
  { key: "porcentaje", label: "Porcentaje", type: "number" as const },
];

/** Página de TIPOS DE RETENCIÓN, con el interruptor de empresa agente de retención arriba. */
export function TiposRetencionPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Tipos de retención" description="Retenciones de renta e IVA con su código SRI y porcentaje." />
      <AgenteRetencionSwitch />
      <Suspense fallback={null}>
        <CatalogoPanel<TipoRetencion, TipoRetencionInput>
          tableId="catalogos-tipos-retencion"
          etiqueta="Tipo de retención"
          recurso={tiposRetencionApi}
          columnas={COLUMNAS}
          camposFiltro={CAMPOS_FILTRO}
          campos={(registro) => [
            { etiqueta: "Tipo", valor: registro.tipo },
            { etiqueta: "Código SRI", valor: registro.codigoSri },
            { etiqueta: "Porcentaje", valor: formatearPorcentaje(registro.porcentaje) },
            { etiqueta: "Nombre", valor: registro.nombre },
          ]}
          nombreRegistro={(registro) => registro.nombre}
          formulario={(props) => <TipoRetencionForm {...props} />}
        />
      </Suspense>
    </div>
  );
}
