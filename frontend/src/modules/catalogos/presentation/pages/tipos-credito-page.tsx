"use client";

import { Suspense } from "react";
import { PageHeader } from "@/shared/components/page-header";
import type { TipoCredito, TipoCreditoInput } from "@/modules/catalogos/domain/entities";
import { tiposCreditoApi } from "@/modules/catalogos/infrastructure/catalogos-api";
import { CatalogoPanel } from "../components/catalogo-panel";
import { columnaCatalogo, columnaEstado, textoSiNo } from "../components/columna-catalogo";
import { SI_NO } from "../components/filtros-catalogo";
import { TipoCreditoForm } from "../forms/tipo-credito-form";

const COLUMNAS = [
  columnaCatalogo<TipoCredito>("nombre", "NOMBRE", (registro) => registro.nombre),
  columnaCatalogo<TipoCredito>("cuotas", "CUOTAS", (registro) => registro.cuotas),
  columnaCatalogo<TipoCredito>("periodicidad", "PERIODICIDAD", (registro) => registro.periodicidad),
  columnaCatalogo<TipoCredito>("orden", "ORDEN", (registro) => registro.orden),
  columnaCatalogo<TipoCredito>("aplica_venta", "VENTA", (registro) => (registro.aplicaVenta ? "Si" : "No"), (registro) => textoSiNo(registro.aplicaVenta)),
  columnaCatalogo<TipoCredito>("aplica_compra", "COMPRA", (registro) => (registro.aplicaCompra ? "Si" : "No"), (registro) => textoSiNo(registro.aplicaCompra)),
  columnaEstado<TipoCredito>(),
];

const CAMPOS_FILTRO = [
  { key: "nombre", label: "Nombre", type: "text" as const },
  { key: "cuotas", label: "Cuotas", type: "number" as const },
  {
    key: "periodicidad",
    label: "Periodicidad",
    type: "enum" as const,
    options: [
      { value: "MENSUAL", label: "Mensual" },
      { value: "SEMANAL", label: "Semanal" },
    ],
  },
  { key: "orden", label: "Orden", type: "number" as const },
  { key: "aplica_venta", label: "Venta", type: "enum" as const, options: SI_NO },
  { key: "aplica_compra", label: "Compra", type: "enum" as const, options: SI_NO },
];

/** Página de TIPOS DE CRÉDITO (catálogo con cuotas, periodicidad y aplicación en venta y compra). */
export function TiposCreditoPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Tipos de crédito"
        description="Cuotas, periodicidad y aplicación en venta y compra de cada tipo de crédito."
      />
      <Suspense fallback={null}>
        <CatalogoPanel<TipoCredito, TipoCreditoInput>
          tableId="catalogos-tipos-credito"
          etiqueta="Tipo de crédito"
          recurso={tiposCreditoApi}
          columnas={COLUMNAS}
          camposFiltro={CAMPOS_FILTRO}
          conAcciones
          campos={(registro) => [
            { etiqueta: "Nombre", valor: registro.nombre },
            { etiqueta: "Cuotas", valor: registro.cuotas },
            { etiqueta: "Periodicidad", valor: registro.periodicidad },
            { etiqueta: "Orden", valor: registro.orden },
            { etiqueta: "Aplica en venta", valor: textoSiNo(registro.aplicaVenta) },
            { etiqueta: "Aplica en compra", valor: textoSiNo(registro.aplicaCompra) },
          ]}
          nombreRegistro={(registro) => registro.nombre}
          formulario={(props) => <TipoCreditoForm {...props} />}
        />
      </Suspense>
    </div>
  );
}
