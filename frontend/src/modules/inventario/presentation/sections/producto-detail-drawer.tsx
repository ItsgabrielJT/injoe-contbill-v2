"use client";

import { useRef, useState } from "react";
import { FileTextIcon, PencilIcon, Trash2Icon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { SimpleSelect } from "@/shared/components/simple-select";
import { StatusBadge } from "@/shared/components/status-badge";
import {
  etiquetaImpuesto,
  etiquetaMovimiento,
  formatoCantidad,
  formatoFecha,
  formatoPrecio,
  type Existencia,
  type ItemKardex,
  type Producto,
} from "@/modules/inventario/domain/entities";
import { descargarElementoComoPdf } from "@/modules/inventario/infrastructure/descargar-pdf";
import { aMayusculas } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";

const TEXTO_VACIO = "—";

interface ProductoDetailDrawerProps {
  producto: Producto | null;
  existencias: Existencia[];
  kardex: ItemKardex[];
  bodegaKardex: number | "all";
  onBodegaKardexChange: (bodega: number | "all") => void;
  onCerrar: () => void;
  onEditar: (producto: Producto) => void;
  onEliminar: (producto: Producto) => void;
  onError: (mensaje: string) => void;
}

/** Drawer de detalle de PRODUCTO: datos, stock y kardex, con EDITAR, ELIMINAR y PDF dentro. */
export function ProductoDetailDrawer({
  producto,
  existencias,
  kardex,
  bodegaKardex,
  onBodegaKardexChange,
  onCerrar,
  onEditar,
  onEliminar,
  onError,
}: Readonly<ProductoDetailDrawerProps>) {
  const cuerpoRef = useRef<HTMLDivElement>(null);
  const [exportando, setExportando] = useState(false);

  async function descargarPdf() {
    if (!producto || !cuerpoRef.current) return;
    setExportando(true);
    try {
      await descargarElementoComoPdf(cuerpoRef.current, `producto-${producto.codigo}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : "No se pudo generar el PDF");
    } finally {
      setExportando(false);
    }
  }

  const bodegasKardex = Array.from(new Map([
    ...existencias.map((item) => [item.bodegaId, item.bodegaNombre] as const),
    ...kardex.flatMap((item) => [
      [item.bodegaId, item.bodegaNombre] as const,
      ...(item.bodegaDestinoId ? [[item.bodegaDestinoId, item.bodegaDestinoNombre ?? ""] as const] : []),
    ]),
  ]).entries()).map(([id, nombre]) => ({ value: id, label: nombre ?? "" }));

  const visibles = bodegaKardex === "all" ? existencias : existencias.filter((item) => item.bodegaId === bodegaKardex);
  const movimientos = bodegaKardex === "all"
    ? kardex
    : kardex.filter((item) => item.bodegaId === bodegaKardex || item.bodegaDestinoId === bodegaKardex);

  return (
    <AppDrawer
      open={producto !== null}
      onOpenChange={(abierto) => {
        if (!abierto) onCerrar();
      }}
      width="xl"
      title={aMayusculas(producto?.nombre ?? "") ?? ""}
      description={producto ? `${producto.codigo.toUpperCase()} · ${formatoPrecio(producto.precioVenta)}` : undefined}
      footer={
        producto ? (
          <div className="flex w-full flex-wrap items-center gap-2">
            <AppButton type="button" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(producto)}>
              Editar
            </AppButton>
            <AppButton
              type="button"
              variant="outline"
              leftIcon={<FileTextIcon className="h-4 w-4" />}
              disabled={exportando}
              loading={exportando}
              onClick={() => void descargarPdf()}
            >
              Descargar PDF
            </AppButton>
            <AppButton
              type="button"
              variant="danger"
              className="ml-auto"
              leftIcon={<Trash2Icon className="h-4 w-4" />}
              onClick={() => onEliminar(producto)}
            >
              Eliminar
            </AppButton>
          </div>
        ) : null
      }
    >
      {producto ? (
        <div ref={cuerpoRef} className="space-y-6">
          <section className="grid gap-3 sm:grid-cols-2">
            <Dato etiqueta="Código" valor={producto.codigo} />
            <Dato etiqueta="Código de barras" valor={producto.codigoBarras ?? TEXTO_VACIO} />
            <Dato etiqueta="Categoría" valor={producto.categoriaNombre ?? TEXTO_VACIO} />
            <Dato etiqueta="Precio de venta" valor={formatoPrecio(producto.precioVenta)} />
            <Dato etiqueta="Impuesto" valor={etiquetaImpuesto(producto.tipoImpuesto)} mayusculas={false} />
            <Dato
              etiqueta="Stock total"
              valor={producto.aplicaInventario ? formatoCantidad(producto.stockTotal) : "No aplica"}
            />
            <Dato etiqueta="Stock mínimo" valor={formatoCantidad(producto.stockMinimo)} />
            <Dato etiqueta="Unidad de medida" valor={producto.unidadMedida} />
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Estado</p>
              <StatusBadge active={producto.activo} />
            </div>
            <Dato etiqueta="Descripción" valor={producto.descripcion ?? TEXTO_VACIO} />
          </section>

          <section className="space-y-3">
            <h3 className="font-medium">Stock por bodega</h3>
            <div className="max-w-xs">
              <SimpleSelect
                options={bodegasKardex}
                value={bodegaKardex === "all" ? null : bodegaKardex}
                onChange={(valor) => onBodegaKardexChange(valor ?? "all")}
                placeholder="Todas las bodegas"
              />
            </div>
            {visibles.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin existencias.</p>
            ) : (
              <ul className="space-y-1 text-sm">
                {visibles.map((item) => (
                  <li key={item.bodegaId} className="uppercase">{item.bodegaNombre}: {formatoCantidad(item.cantidad)}</li>
                ))}
              </ul>
            )}
          </section>

          <section className="space-y-3">
            <h3 className="font-medium">Kardex</h3>
            <div className="overflow-x-auto text-sm">
              <table className="w-full">
                <thead>
                  <tr className="text-left text-muted-foreground">
                    <th className="py-1 uppercase">Fecha</th>
                    <th className="uppercase">Tipo</th>
                    <th className="uppercase">Bodega</th>
                    <th className="uppercase">Cantidad</th>
                    <th className="uppercase">Stock</th>
                  </tr>
                </thead>
                <tbody>
                  {movimientos.map((item) => {
                    const stockVisible = bodegaKardex === "all"
                      ? `${formatoCantidad(item.stockOrigenDespues)}${item.stockDestinoDespues != null ? ` / ${formatoCantidad(item.stockDestinoDespues)}` : ""}`
                      : item.bodegaId === bodegaKardex
                        ? formatoCantidad(item.stockOrigenDespues)
                        : formatoCantidad(item.stockDestinoDespues ?? 0);
                    return (
                      <tr key={`${item.movimientoId}-${item.codigo}`} className="border-t">
                        <td className="py-1">{formatoFecha(item.creadoEn)}</td>
                        <td>{etiquetaMovimiento(item.tipo)}</td>
                        <td className="uppercase">{item.bodegaDestinoNombre ? `${item.bodegaNombre} → ${item.bodegaDestinoNombre}` : item.bodegaNombre}</td>
                        <td>{formatoCantidad(item.cantidad)}</td>
                        <td>{stockVisible}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      ) : null}
    </AppDrawer>
  );
}

function Dato({ etiqueta, valor, mayusculas = true }: Readonly<{ etiqueta: string; valor: string; mayusculas?: boolean }>) {
  return (
    <div className="space-y-1">
      <p className="text-xs text-muted-foreground">{etiqueta}</p>
      <p className={cn("text-sm font-medium", mayusculas && "uppercase")}>{valor}</p>
    </div>
  );
}
