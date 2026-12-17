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
  columnaCatalogo<TipoCredito>("aplica_venta", "VENTA", (registro) => (registro.aplicaVenta ? "SI" : "NO"), (registro) => textoSiNo(registro.aplicaVenta)),
  columnaCatalogo<TipoCredito>("aplica_compra", "COMPRA", (registro) => (registro.aplicaCompra ? "SI" : "NO"), (registro) => textoSiNo(registro.aplicaCompra)),
  columnaEstado<TipoCredito>(),
];

const CAMPOS_FILTRO = [
  { key: "nombre", label: "NOMBRE", type: "text" as const },
  { key: "cuotas", label: "CUOTAS", type: "number" as const },
  {
    key: "periodicidad",
    label: "PERIODICIDAD",
    type: "enum" as const,
    options: [
      { value: "MENSUAL", label: "MENSUAL" },
      { value: "SEMANAL", label: "SEMANAL" },
    ],
  },
  { key: "orden", label: "ORDEN", type: "number" as const },
  { key: "aplica_venta", label: "VENTA", type: "enum" as const, options: SI_NO },
  { key: "aplica_compra", label: "COMPRA", type: "enum" as const, options: SI_NO },
];

/** Página de TIPOS DE CRÉDITO (catálogo con cuotas, periodicidad y aplicación en venta y compra). */
export function TiposCreditoPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="TIPOS DE CRÉDITO"
        description="CUOTAS, PERIODICIDAD Y APLICACIÓN EN VENTA Y COMPRA DE CADA TIPO DE CRÉDITO."
      />
      <Suspense fallback={null}>
        <CatalogoPanel<TipoCredito, TipoCreditoInput>
          tableId="catalogos-tipos-credito"
          etiqueta="TIPO DE CRÉDITO"
          recurso={tiposCreditoApi}
          columnas={COLUMNAS}
          camposFiltro={CAMPOS_FILTRO}
          conAcciones
          campos={(registro) => [
            { etiqueta: "NOMBRE", valor: registro.nombre },
            { etiqueta: "CUOTAS", valor: registro.cuotas },
            { etiqueta: "PERIODICIDAD", valor: registro.periodicidad },
            { etiqueta: "ORDEN", valor: registro.orden },
            { etiqueta: "APLICA EN VENTA", valor: textoSiNo(registro.aplicaVenta) },
            { etiqueta: "APLICA EN COMPRA", valor: textoSiNo(registro.aplicaCompra) },
          ]}
          nombreRegistro={(registro) => registro.nombre}
          formulario={(props) => <TipoCreditoForm {...props} />}
        />
      </Suspense>
    </div>
  );
}
