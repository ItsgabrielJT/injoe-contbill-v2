"use client";

import { MapPinIcon, PencilIcon, PercentIcon, Trash2Icon, TruckIcon } from "lucide-react";
import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { SectionCard } from "@/shared/components/section-card";
import { StatusBadge } from "@/shared/components/status-badge";
import { WhatsappLink } from "@/shared/components/whatsapp-link";
import { Badge } from "@/shared/components/ui/badge";
import { aMayusculas } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";
import type { Proveedor } from "@/modules/proveedores/domain/entities";
import { etiquetaTipoPersona, formatRetentionLabel } from "@/modules/proveedores/domain/labels";

interface Props {
  proveedor: Proveedor | null;
  cambiandoEstado: boolean;
  onCerrar: () => void;
  onEditar: (proveedor: Proveedor) => void;
  onCambiarEstado: (proveedor: Proveedor) => void;
  onEliminar: (proveedor: Proveedor) => void;
}

function Dato({
  etiqueta,
  valor,
  mayusculas = true,
}: Readonly<{ etiqueta: string; valor: ReactNode; mayusculas?: boolean }>) {
  const vacio = valor === null || valor === undefined || valor === "";
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className={cn("text-sm break-words text-foreground", mayusculas && !vacio && "uppercase")}>{vacio ? "—" : valor}</dd>
    </div>
  );
}

/** Detalle de un proveedor en drawer: datos, ubicación, retenciones y acciones (Editar, Activar/Desactivar, Eliminar). */
export function ProveedorDetailDrawer({ proveedor, cambiandoEstado, onCerrar, onEditar, onCambiarEstado, onEliminar }: Props) {
  return (
    <AppDrawer
      open={proveedor !== null}
      onOpenChange={(abierto) => {
        if (!abierto) onCerrar();
      }}
      title={aMayusculas(proveedor?.nombres ?? "") ?? ""}
      description="Detalle del proveedor"
      width="md"
      footer={
        proveedor ? (
          <div className="flex w-full flex-wrap justify-end gap-2">
            <AppButton variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(proveedor)}>
              Editar
            </AppButton>
            <AppButton variant="secondary" loading={cambiandoEstado} onClick={() => onCambiarEstado(proveedor)}>
              {proveedor.activo ? "Desactivar" : "Activar"}
            </AppButton>
            <AppButton variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => onEliminar(proveedor)}>
              Eliminar
            </AppButton>
          </div>
        ) : undefined
      }
    >
      {proveedor ? (
        <div className="flex flex-col gap-4">
          <div>
            <StatusBadge active={proveedor.activo} />
          </div>

          <SectionCard dense title="Datos generales y contacto" icon={TruckIcon}>
            <dl className="grid gap-3 sm:grid-cols-2">
              <Dato etiqueta="RUC / Cédula" valor={proveedor.identificacion} />
              <Dato etiqueta="Nombre" valor={proveedor.nombres} />
              <Dato etiqueta="Tipo" valor={etiquetaTipoPersona(proveedor.tipoPersona)} />
              <Dato etiqueta="Razón social" valor={proveedor.razonSocial} />
              <Dato etiqueta="Grupo de proveedor" valor={proveedor.grupoProveedorNombre} />
              <Dato
                etiqueta="Teléfono"
                valor={proveedor.telefono ? <WhatsappLink phone={proveedor.telefono} /> : null}
                mayusculas={false}
              />
              <Dato etiqueta="Correo" valor={proveedor.correo} mayusculas={false} />
              <Dato etiqueta="Dirección" valor={proveedor.direccion} />
              <div className="sm:col-span-2">
                <Dato etiqueta="Notas" valor={proveedor.notas} />
              </div>
            </dl>
          </SectionCard>

          <SectionCard dense title="Ubicación" icon={MapPinIcon}>
            <dl className="grid gap-3 sm:grid-cols-3">
              <Dato etiqueta="Provincia" valor={proveedor.provinciaNombre} />
              <Dato etiqueta="Cantón" valor={proveedor.cantonNombre} />
              <Dato etiqueta="Parroquia" valor={proveedor.parroquiaNombre} />
            </dl>
          </SectionCard>

          <SectionCard dense title="Retenciones asignadas" icon={PercentIcon}>
            {proveedor.tiposRetencion.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin retenciones asignadas.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {proveedor.tiposRetencion.map((item) => (
                  <Badge key={item.id} variant="secondary" className="py-1 text-xs font-normal">
                    {formatRetentionLabel(item)}
                  </Badge>
                ))}
              </div>
            )}
          </SectionCard>
        </div>
      ) : null}
    </AppDrawer>
  );
}
