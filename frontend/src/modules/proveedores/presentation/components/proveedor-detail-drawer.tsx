"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { StatusBadge } from "@/shared/components/status-badge";
import type { Proveedor } from "@/modules/proveedores/domain/entities";
import { aMayusculas } from "@/shared/lib/formato";

interface Props {
  proveedor: Proveedor | null;
  cambiandoEstado: boolean;
  onCerrar: () => void;
  onEditar: (proveedor: Proveedor) => void;
  onCambiarEstado: (proveedor: Proveedor) => void;
  onEliminar: (proveedor: Proveedor) => void;
}

function Dato({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: string | null | undefined }>) {
  const texto = valor === null || valor === undefined || valor === "" ? "—" : valor;
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs uppercase text-muted-foreground">{etiqueta}</dt>
      <dd className="text-sm uppercase text-foreground">{texto}</dd>
    </div>
  );
}

/** Detalle de un proveedor en drawer, con EDITAR, ACTIVAR/DESACTIVAR y ELIMINAR (handlers de la página). */
export function ProveedorDetailDrawer({ proveedor, cambiandoEstado, onCerrar, onEditar, onCambiarEstado, onEliminar }: Props) {
  return (
    <AppDrawer
      open={proveedor !== null}
      onOpenChange={(abierto) => {
        if (!abierto) onCerrar();
      }}
      title={aMayusculas(proveedor?.nombres ?? "") ?? ""}
      description="DETALLE DEL PROVEEDOR"
      width="md"
      footer={
        proveedor ? (
          <div className="flex w-full flex-wrap justify-end gap-2">
            <AppButton variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(proveedor)}>
              EDITAR
            </AppButton>
            <AppButton variant="secondary" loading={cambiandoEstado} onClick={() => onCambiarEstado(proveedor)}>
              {proveedor.activo ? "DESACTIVAR" : "ACTIVAR"}
            </AppButton>
            <AppButton variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => onEliminar(proveedor)}>
              ELIMINAR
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
            <Dato etiqueta="RUC / CÉDULA" valor={proveedor.identificacion} />
            <Dato etiqueta="NOMBRE" valor={proveedor.nombres} />
            <Dato etiqueta="GRUPO DE PROVEEDOR" valor={proveedor.grupoProveedorNombre} />
            <Dato etiqueta="TIPO" valor={proveedor.tipoPersona === "PERSONA_JURIDICA" ? "PERSONA JURÍDICA" : "PERSONA NATURAL"} />
            <Dato etiqueta="RAZÓN SOCIAL" valor={proveedor.razonSocial} />
            <Dato etiqueta="TELÉFONO" valor={proveedor.telefono} />
            <Dato etiqueta="CORREO" valor={proveedor.correo} />
            <Dato etiqueta="DIRECCIÓN" valor={proveedor.direccion} />
            <Dato etiqueta="TELÉFONO FISCAL" valor={proveedor.telefonoFiscal} />
            <Dato etiqueta="CORREO FISCAL" valor={proveedor.correoFiscal} />
            <Dato etiqueta="DIRECCIÓN FISCAL" valor={proveedor.direccionFiscal} />
            <Dato etiqueta="NOTAS" valor={proveedor.notas} />
          </dl>
        </div>
      ) : null}
    </AppDrawer>
  );
}
