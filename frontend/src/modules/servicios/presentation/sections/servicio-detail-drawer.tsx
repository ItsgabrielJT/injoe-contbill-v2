"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { SectionCard } from "@/shared/components/section-card";
import { aMayusculas, formatearFechaHora } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";
import { etiquetaCategoria, etiquetaImpuesto, type Servicio } from "@/modules/servicios/domain/entities";

const TEXTO_VACIO = "—";

function formatoPrecio(valor: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(valor);
}

interface ServicioDetalleDrawerProps {
  abierto: boolean;
  servicio: Servicio | null;
  onCerrar: () => void;
  onEditar: (servicio: Servicio) => void;
  onEliminar: (servicio: Servicio) => void;
}

function Dato({ etiqueta, valor, mayusculas = true }: Readonly<{ etiqueta: string; valor: string; mayusculas?: boolean }>) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className={cn("text-sm font-medium break-words", mayusculas && "uppercase")}>{valor}</dd>
    </div>
  );
}

function Seccion({ titulo, children }: Readonly<{ titulo: string; children: ReactNode }>) {
  return <SectionCard dense title={titulo}>{children}</SectionCard>;
}

/** Drawer de detalle de servicio: datos, precio e impuesto, y acciones EDITAR (modal) y ELIMINAR (confirmación en la página). */
export function ServicioDetalleDrawer({ abierto, servicio, onCerrar, onEditar, onEliminar }: Readonly<ServicioDetalleDrawerProps>) {
  return (
    <AppDrawer
      open={abierto && servicio !== null}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={servicio ? (aMayusculas(servicio.nombre) ?? "") : "Servicio"}
      description="Detalle del servicio"
      width="lg"
    >
      {servicio ? (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className={servicio.activo ? "chip chip--success" : "chip chip--neutral"}>
              {servicio.activo ? "Activo" : "Inactivo"}
            </span>
            <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(servicio)}>
              Editar
            </AppButton>
            <AppButton size="sm" variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => onEliminar(servicio)}>
              Eliminar
            </AppButton>
          </div>

          <Seccion titulo="Datos del servicio">
            <dl className="grid gap-3 sm:grid-cols-2">
              <Dato etiqueta="Código" valor={servicio.codigo || TEXTO_VACIO} />
              <Dato etiqueta="Nombre" valor={servicio.nombre || TEXTO_VACIO} />
              <Dato etiqueta="Categoría" valor={etiquetaCategoria(servicio.categoria)} mayusculas={false} />
              <Dato etiqueta="Descripción" valor={servicio.descripcion ?? TEXTO_VACIO} />
              <Dato etiqueta="Creado en" valor={formatearFechaHora(servicio.creadoEn) || TEXTO_VACIO} mayusculas={false} />
            </dl>
          </Seccion>

          <Seccion titulo="Precio e impuesto">
            <dl className="grid gap-3 sm:grid-cols-2">
              <Dato etiqueta="Precio de venta" valor={formatoPrecio(servicio.precioVenta)} mayusculas={false} />
              <Dato etiqueta="Peso" valor={servicio.peso !== null ? String(servicio.peso) : TEXTO_VACIO} mayusculas={false} />
              <Dato etiqueta="Tipo de impuesto" valor={etiquetaImpuesto(servicio.tipoImpuesto)} mayusculas={false} />
              <Dato etiqueta="Aplica IVA" valor={servicio.aplicaIva ? "Sí" : "No"} mayusculas={false} />
            </dl>
          </Seccion>
        </div>
      ) : null}
    </AppDrawer>
  );
}
