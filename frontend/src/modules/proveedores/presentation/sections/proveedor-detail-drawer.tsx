"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { StatusBadge } from "@/shared/components/status-badge";
import type { Proveedor } from "@/modules/proveedores/domain/entities";
import { aMayusculas } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";

interface Props {
  proveedor: Proveedor | null;
  cambiandoEstado: boolean;
  onCerrar: () => void;
  onEditar: (proveedor: Proveedor) => void;
  onCambiarEstado: (proveedor: Proveedor) => void;
  onEliminar: (proveedor: Proveedor) => void;
}

function Dato({ etiqueta, valor, mayusculas = true }: Readonly<{ etiqueta: string; valor: string | null | undefined; mayusculas?: boolean }>) {
  const texto = valor === null || valor === undefined || valor === "" ? "—" : valor;
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className={cn("text-sm text-foreground", mayusculas && "uppercase")}>{texto}</dd>
    </div>
  );
}

/** Detalle de un proveedor en drawer, con Editar, Activar/Desactivar y Eliminar (handlers de la página). */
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
        <div className="flex flex-col gap-5">
          <div>
            <StatusBadge active={proveedor.activo} />
          </div>
          <dl className="grid gap-3 sm:grid-cols-2">
            <Dato etiqueta="RUC / Cédula" valor={proveedor.identificacion} />
            <Dato etiqueta="Nombre" valor={proveedor.nombres} />
            <Dato etiqueta="Grupo de proveedor" valor={proveedor.grupoProveedorNombre} />
            <Dato etiqueta="Tipo" valor={proveedor.tipoPersona === "PERSONA_JURIDICA" ? "Persona jurídica" : "Persona natural"} mayusculas={false} />
            <Dato etiqueta="Razón social" valor={proveedor.razonSocial} />
            <Dato etiqueta="Teléfono" valor={proveedor.telefono} />
            <Dato etiqueta="Correo" valor={proveedor.correo} mayusculas={false} />
            <Dato etiqueta="Dirección" valor={proveedor.direccion} />
            <Dato etiqueta="Teléfono fiscal" valor={proveedor.telefonoFiscal} />
            <Dato etiqueta="Correo fiscal" valor={proveedor.correoFiscal} mayusculas={false} />
            <Dato etiqueta="Dirección fiscal" valor={proveedor.direccionFiscal} />
            <Dato etiqueta="Notas" valor={proveedor.notas} />
          </dl>
        </div>
      ) : null}
    </AppDrawer>
  );
}
