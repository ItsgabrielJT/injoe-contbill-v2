"use client";

import { PlusIcon } from "lucide-react";
import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { fieldControlClass } from "@/shared/components/field-styles";
import { Input } from "@/shared/components/ui/input";
import type { ItemCatalogoCompra } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import {
  aceptarDecimal,
  decimalDentroDeLimites,
  esTipoImpuesto,
  LIMITE_CANTIDAD,
  LIMITE_DESCUENTO,
  LIMITE_PRECIO,
  numeroDeTexto,
  type CompraItemValues,
} from "./form-values";

export interface CompraItemAddRowProps {
  /** Proveedor elegido: el buscador muestra sus precios de compra. */
  proveedorId: number | null;
  /** Bodega de la cabecera: la línea nueva se guarda con ella. */
  bodegaId: number | null;
  onAgregar: (item: CompraItemValues) => void;
}

function claveCatalogo(item: ItemCatalogoCompra): string {
  return `${item.tipo === "PRODUCTO" ? "P" : "S"}-${item.id}`;
}

/** Fila de alta del detalle: buscador de producto o servicio (3+ caracteres), cantidad, precio, descuento y AGREGAR. */
export function CompraItemAddRow({ proveedorId, bodegaId, onAgregar }: Readonly<CompraItemAddRowProps>) {
  const [seleccionado, setSeleccionado] = useState<ItemCatalogoCompra | null>(null);
  const [cantidad, setCantidad] = useState("1");
  const [precio, setPrecio] = useState("");
  const [descuento, setDescuento] = useState("0");
  const [error, setError] = useState<string | null>(null);

  function reiniciar() {
    setSeleccionado(null);
    setCantidad("1");
    setPrecio("");
    setDescuento("0");
  }

  function elegir(item: ItemCatalogoCompra | null) {
    setError(null);
    setSeleccionado(item);
    if (item === null) return;
    setPrecio(item.precioCompra !== null ? String(item.precioCompra) : "");
  }

  function agregar() {
    setError(null);
    if (!seleccionado) {
      setError("Selecciona un producto o servicio");
      return;
    }
    const cantidadNumero = numeroDeTexto(cantidad);
    if (cantidadNumero === null || cantidadNumero <= 0) {
      setError("La cantidad debe ser mayor que 0");
      return;
    }
    if (!decimalDentroDeLimites(cantidad, LIMITE_CANTIDAD)) {
      setError("La cantidad admite hasta 12 enteros y 6 decimales");
      return;
    }
    const precioNumero = numeroDeTexto(precio);
    if (precioNumero === null || precioNumero < 0) {
      setError("El precio no puede ser negativo");
      return;
    }
    if (!decimalDentroDeLimites(precio, LIMITE_PRECIO)) {
      setError("El precio admite hasta 12 enteros y 6 decimales");
      return;
    }
    const descuentoNumero = numeroDeTexto(descuento);
    if (descuentoNumero === null || descuentoNumero < 0 || descuentoNumero > (LIMITE_DESCUENTO.max ?? 100)) {
      setError("El descuento debe estar entre 0 y 100");
      return;
    }
    if (!decimalDentroDeLimites(descuento, LIMITE_DESCUENTO)) {
      setError("El descuento admite hasta 3 enteros y 2 decimales");
      return;
    }

    onAgregar({
      productoId: seleccionado.tipo === "PRODUCTO" ? seleccionado.id : null,
      servicioId: seleccionado.tipo === "SERVICIO" ? seleccionado.id : null,
      nombre: seleccionado.nombre,
      codigo: seleccionado.codigo ?? "",
      descripcion: seleccionado.nombre,
      bodegaId,
      cantidad,
      precioUnitario: precio,
      descuentoPorcentaje: descuento,
      tipoImpuesto: esTipoImpuesto(seleccionado.tipoImpuesto) ? seleccionado.tipoImpuesto : "15",
    });
    reiniciar();
  }

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-dashed border-border bg-muted/30 p-3">
      <div className="grid gap-3 md:grid-cols-[minmax(0,2fr)_6rem_7rem_6rem_auto] md:items-start">
        <FormField label="Producto o servicio" htmlFor="compra-item-buscar">
          <AsyncSelect<ItemCatalogoCompra>
            id="compra-item-buscar"
            value={seleccionado ? claveCatalogo(seleccionado) : null}
            selectedLabel={seleccionado ? seleccionado.nombre : null}
            uppercase
            fetcher={(search) => comprasApi.buscarItems(search, proveedorId)}
            getValue={claveCatalogo}
            getLabel={(item) => `${item.codigo ? `${item.codigo} · ` : ""}${item.nombre}`}
            queryKey={[COMPRAS_KEY, "items-formulario", proveedorId]}
            placeholder="Buscar producto o servicio (3+ caracteres)…"
            onChange={elegir}
          />
        </FormField>

        <FormField label="Cant." htmlFor="compra-item-cantidad">
          <Input
            id="compra-item-cantidad"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            value={cantidad}
            onChange={(evento) => setCantidad(aceptarDecimal(evento.target.value, cantidad, LIMITE_CANTIDAD))}
            className={fieldControlClass}
          />
        </FormField>

        <FormField label="Precio" htmlFor="compra-item-precio">
          <Input
            id="compra-item-precio"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            value={precio}
            onChange={(evento) => setPrecio(aceptarDecimal(evento.target.value, precio, LIMITE_PRECIO))}
            className={fieldControlClass}
          />
        </FormField>

        <FormField label="% Desc" htmlFor="compra-item-descuento">
          <Input
            id="compra-item-descuento"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            value={descuento}
            onChange={(evento) => setDescuento(aceptarDecimal(evento.target.value, descuento, LIMITE_DESCUENTO))}
            className={fieldControlClass}
          />
        </FormField>

        <div className="flex md:pt-6">
          <AppButton type="button" variant="primary" leftIcon={<PlusIcon aria-hidden="true" />} onClick={agregar}>
            Agregar
          </AppButton>
        </div>
      </div>

      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
