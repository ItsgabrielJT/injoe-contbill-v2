"use client";

import type { GrupoProveedor, GrupoProveedorInput } from "@/modules/catalogos/domain/entities";
import { gruposProveedorApi } from "@/modules/catalogos/infrastructure/catalogos-api";
import { GrupoProveedorForm } from "../forms/grupo-proveedor-form";
import { columnaCatalogo, columnaEstado } from "./columna-catalogo";
import { CatalogoPanel } from "./catalogo-panel";

/** Panel de GRUPOS DE PROVEEDOR. Lo usa la pestaña homónima de /proveedores. */
export function GruposProveedorPanel() {
  return (
    <CatalogoPanel<GrupoProveedor, GrupoProveedorInput>
      tableId="catalogos-grupos-proveedor"
      urlPrefix="g_"
      etiqueta="Grupo de proveedor"
      recurso={gruposProveedorApi}
      columnas={[
        columnaCatalogo<GrupoProveedor>("codigo", "CÓDIGO", (registro) => registro.codigo),
        columnaCatalogo<GrupoProveedor>("nombre", "NOMBRE", (registro) => registro.nombre),
        columnaCatalogo<GrupoProveedor>("descripcion", "DESCRIPCIÓN", (registro) => registro.descripcion ?? ""),
        columnaEstado<GrupoProveedor>(),
      ]}
      camposFiltro={[
        { key: "codigo", label: "Código", type: "text" },
        { key: "nombre", label: "Nombre", type: "text" },
        { key: "descripcion", label: "Descripción", type: "text" },
      ]}
      campos={(registro) => [
        { etiqueta: "Código", valor: registro.codigo },
        { etiqueta: "Nombre", valor: registro.nombre },
        { etiqueta: "Descripción", valor: registro.descripcion },
      ]}
      nombreRegistro={(registro) => registro.nombre}
      formulario={(props) => <GrupoProveedorForm {...props} />}
    />
  );
}
