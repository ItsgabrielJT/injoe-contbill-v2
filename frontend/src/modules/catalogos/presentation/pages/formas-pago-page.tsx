"use client";

import { Suspense } from "react";
import { PageHeader } from "@/shared/components/page-header";
import { Badge } from "@/shared/components/ui/badge";
import { aMayusculas } from "@/shared/lib/formato";
import type { FormaPago, FormaPagoInput } from "@/modules/catalogos/domain/entities";
import { formasPagoApi } from "@/modules/catalogos/infrastructure/catalogos-api";
import { CatalogoPanel } from "../components/catalogo-panel";
import { columnaCatalogo, columnaEstado, textoSiNo } from "../components/columna-catalogo";
import { SI_NO } from "../components/filtros-catalogo";
import { FormaPagoForm } from "../forms/forma-pago-form";

/** Etiqueta "CODIGO - NOMBRE" de la forma de pago SRI, en mayúsculas; null si no tiene. */
function etiquetaSri(registro: FormaPago): string | null {
  if (!registro.formaPagoSriCodigo) return null;
  return aMayusculas(`${registro.formaPagoSriCodigo} - ${registro.formaPagoSriNombre ?? ""}`) ?? null;
}

const COLUMNAS = [
  columnaCatalogo<FormaPago>("codigo", "CÓDIGO", (registro) => registro.codigo, (registro) => (
    <span className="inline-flex items-center gap-2">
      {registro.codigo}
      {registro.esSistema ? <Badge variant="secondary">Sistema</Badge> : null}
    </span>
  )),
  columnaCatalogo<FormaPago>("nombre", "NOMBRE", (registro) => registro.nombre),
  {
    ...columnaCatalogo<FormaPago>("forma_pago_sri", "FORMA DE PAGO SRI", (registro) => etiquetaSri(registro), (registro) => etiquetaSri(registro) ?? "—"),
    enableSorting: false,
  },
  columnaCatalogo<FormaPago>("aplica_venta", "APLICA VENTA", (registro) => (registro.aplicaVenta ? "Si" : "No"), (registro) => textoSiNo(registro.aplicaVenta)),
  columnaCatalogo<FormaPago>("aplica_compra", "APLICA COMPRA", (registro) => (registro.aplicaCompra ? "Si" : "No"), (registro) => textoSiNo(registro.aplicaCompra)),
  columnaEstado<FormaPago>(),
];

const CAMPOS_FILTRO = [
  { key: "codigo", label: "Código", type: "text" as const },
  { key: "nombre", label: "Nombre", type: "text" as const },
  { key: "aplica_venta", label: "Venta", type: "enum" as const, options: SI_NO },
  { key: "aplica_compra", label: "Compra", type: "enum" as const, options: SI_NO },
];

/** Página de FORMAS DE PAGO (código, forma de pago del SRI y aplicación en venta y compra). */
export function FormasPagoPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Formas de pago"
        description="Código, forma de pago del SRI y aplicación en venta y compra de cada forma de pago."
      />
      <Suspense fallback={null}>
        <CatalogoPanel<FormaPago, FormaPagoInput>
          tableId="catalogos-formas-pago"
          etiqueta="Forma de pago"
          recurso={formasPagoApi}
          columnas={COLUMNAS}
          camposFiltro={CAMPOS_FILTRO}
          conAcciones
          protegido={(registro) => registro.esSistema}
          avisoProtegido="Forma de pago del sistema: no se puede desactivar ni eliminar"
          campos={(registro) => [
            { etiqueta: "Código", valor: registro.codigo },
            { etiqueta: "Nombre", valor: registro.nombre },
            { etiqueta: "Descripción", valor: registro.descripcion },
            { etiqueta: "Forma de pago SRI", valor: etiquetaSri(registro) },
            { etiqueta: "Aplica en venta", valor: textoSiNo(registro.aplicaVenta) },
            { etiqueta: "Aplica en compra", valor: textoSiNo(registro.aplicaCompra) },
          ]}
          nombreRegistro={(registro) => registro.nombre}
          formulario={(props) => <FormaPagoForm {...props} />}
        />
      </Suspense>
    </div>
  );
}
