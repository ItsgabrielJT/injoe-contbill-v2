"use client";

import { PencilIcon, Trash2Icon } from "lucide-react";
import type { ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { SectionCard } from "@/shared/components/section-card";
import { cn } from "@/shared/lib/utils";
import { aMayusculas, formatearFecha, formatearFechaHora } from "@/shared/lib/formato";
import { ETIQUETA_TIPO_CLIENTE, type Cliente } from "@/modules/clientes/domain/entities";

const TEXTO_VACIO = "—";

interface ClienteDetalleDrawerProps {
  abierto: boolean;
  cliente: Cliente | null;
  onCerrar: () => void;
  onEditar: (cliente: Cliente) => void;
  onEliminar: (cliente: Cliente) => void;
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

function ListaValores({
  valores,
  indicePrincipal,
  mayusculas = true,
}: Readonly<{ valores: string[]; indicePrincipal: number | null; mayusculas?: boolean }>) {
  if (valores.length === 0) {
    return <p className="text-sm text-muted-foreground">Sin registros.</p>;
  }
  return (
    <ul className="flex flex-col gap-1.5 text-sm">
      {valores.map((valor, indice) => (
        <li key={`${indice}-${valor}`} className={cn("break-words", mayusculas && "uppercase")}>
          {valor}
          {indice === indicePrincipal ? <span className="ml-2 text-xs text-primary">Principal</span> : null}
        </li>
      ))}
    </ul>
  );
}

/** Drawer de detalle de cliente: datos, contactos y acciones EDITAR (modal) y ELIMINAR (confirmación en la página). */
export function ClienteDetalleDrawer({ abierto, cliente, onCerrar, onEditar, onEliminar }: Readonly<ClienteDetalleDrawerProps>) {
  return (
    <AppDrawer
      open={abierto && cliente !== null}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={cliente ? (aMayusculas(cliente.nombres) ?? "") : "Cliente"}
      description="Detalle del cliente"
      width="lg"
    >
      {cliente ? (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className={cliente.activo ? "chip chip--success" : "chip chip--neutral"}>
              {cliente.activo ? "Activo" : "Inactivo"}
            </span>
            <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(cliente)}>
              Editar
            </AppButton>
            <AppButton size="sm" variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => onEliminar(cliente)}>
              Eliminar
            </AppButton>
          </div>

          <Seccion titulo="Datos del cliente">
            <dl className="grid gap-3 sm:grid-cols-2">
              <Dato etiqueta="Cédula / RUC" valor={cliente.identificacion || TEXTO_VACIO} />
              <Dato etiqueta="Tipo" valor={ETIQUETA_TIPO_CLIENTE[cliente.tipoCliente]} mayusculas={false} />
              <Dato etiqueta="Nombres" valor={cliente.nombres || TEXTO_VACIO} />
              <Dato etiqueta="Razón social" valor={cliente.razonSocial ?? TEXTO_VACIO} />
              <Dato etiqueta="Fecha de nacimiento" valor={formatearFecha(cliente.fechaNacimiento) || TEXTO_VACIO} mayusculas={false} />
              <Dato etiqueta="Creado en" valor={formatearFechaHora(cliente.creadoEn) || TEXTO_VACIO} mayusculas={false} />
            </dl>
          </Seccion>

          <Seccion titulo="Ubicación">
            <dl className="grid gap-3 sm:grid-cols-3">
              <Dato etiqueta="Provincia" valor={cliente.provincia ?? TEXTO_VACIO} />
              <Dato etiqueta="Cantón" valor={cliente.canton ?? TEXTO_VACIO} />
              <Dato etiqueta="Parroquia" valor={cliente.parroquia ?? TEXTO_VACIO} />
            </dl>
          </Seccion>

          <Seccion titulo="Contactos">
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1">
                <span className="text-xs text-muted-foreground">Correos</span>
                <ListaValores valores={cliente.correos} indicePrincipal={cliente.indiceCorreoPrincipal} mayusculas={false} />
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-xs text-muted-foreground">Teléfonos</span>
                <ListaValores valores={cliente.telefonos} indicePrincipal={cliente.indiceTelefonoPrincipal} />
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-xs text-muted-foreground">Direcciones</span>
                <ListaValores valores={cliente.direcciones} indicePrincipal={cliente.indiceDireccionPrincipal} />
              </div>
            </div>
          </Seccion>

          <Seccion titulo="Datos fiscales y notas">
            <dl className="grid gap-3 sm:grid-cols-2">
              <Dato etiqueta="Dirección fiscal" valor={cliente.direccionFiscal ?? TEXTO_VACIO} />
              <Dato etiqueta="Teléfono fiscal" valor={cliente.telefonoFiscal ?? TEXTO_VACIO} />
              <Dato etiqueta="Correo fiscal" valor={cliente.correoFiscal ?? TEXTO_VACIO} mayusculas={false} />
              <Dato etiqueta="Notas" valor={cliente.notas ?? TEXTO_VACIO} />
            </dl>
          </Seccion>
        </div>
      ) : null}
    </AppDrawer>
  );
}
