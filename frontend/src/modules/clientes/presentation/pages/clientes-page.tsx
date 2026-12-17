"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PlusIcon } from "lucide-react";
import { useCallback, useState } from "react";
import { toast } from "sonner";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { Cliente } from "@/modules/clientes/domain/entities";
import { CLIENTES_KEY } from "@/modules/clientes/domain/query-keys";
import { eliminarCliente } from "@/modules/clientes/infrastructure/clientes-api";
import { ClienteFormModal } from "@/modules/clientes/presentation/modals/cliente-form-modal";
import { ClienteDetalleDrawer } from "@/modules/clientes/presentation/sections/cliente-detail-drawer";
import { ClientesTableSection } from "@/modules/clientes/presentation/sections/clientes-table-section";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { PageHeader } from "@/shared/components/page-header";
import { isApiError } from "@/shared/infrastructure/http/http-error";

/** Página de clientes: listado con filtros, drawer de detalle y modal para crear o editar. */
export function ClientesPage() {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const [clienteDetalle, setClienteDetalle] = useState<Cliente | null>(null);
  const [formAbierto, setFormAbierto] = useState(false);
  const [clienteEdicion, setClienteEdicion] = useState<Cliente | null>(null);
  const [clienteAEliminar, setClienteAEliminar] = useState<Cliente | null>(null);

  const abrirDetalle = useCallback((fila: Cliente) => setClienteDetalle(fila), []);

  const abrirEdicion = useCallback((fila: Cliente) => {
    setClienteDetalle(null);
    setClienteEdicion(fila);
    setFormAbierto(true);
  }, []);

  const pedirEliminar = useCallback((fila: Cliente) => setClienteAEliminar(fila), []);

  const eliminar = useMutation({
    mutationFn: (cliente: Cliente) => eliminarCliente(token, cliente.id),
    onSuccess: (_, cliente) => {
      toast.success("Cliente eliminado");
      void queryClient.invalidateQueries({ queryKey: [CLIENTES_KEY] });
      setClienteAEliminar(null);
      setClienteDetalle((actual) => (actual?.id === cliente.id ? null : actual));
    },
    onError: (error) => {
      toast.error(isApiError(error) ? error.message : "No se pudo eliminar el cliente");
    },
  });

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Clientes" description="Fichas y contactos del punto activo." />

      <ClientesTableSection
        onAbrir={abrirDetalle}
        onEditar={abrirEdicion}
        onEliminar={pedirEliminar}
        toolbarActions={
          <AppButton
            leftIcon={<PlusIcon className="h-4 w-4" />}
            onClick={() => {
              setClienteEdicion(null);
              setFormAbierto(true);
            }}
          >
            Nuevo cliente
          </AppButton>
        }
      />

      <ClienteDetalleDrawer
        abierto={clienteDetalle !== null}
        cliente={clienteDetalle}
        onCerrar={() => setClienteDetalle(null)}
        onEditar={abrirEdicion}
        onEliminar={pedirEliminar}
      />

      <ClienteFormModal
        abierto={formAbierto}
        cliente={clienteEdicion}
        onCerrar={() => {
          setFormAbierto(false);
          setClienteEdicion(null);
        }}
      />

      <AppConfirmDialog
        open={clienteAEliminar !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setClienteAEliminar(null);
        }}
        title="Eliminar cliente"
        description={
          clienteAEliminar
            ? `Se eliminará ${clienteAEliminar.nombres} (${clienteAEliminar.identificacion}). Esta acción no se puede deshacer.`
            : "Esta acción no se puede deshacer."
        }
        confirmLabel="Eliminar cliente"
        tone="danger"
        loading={eliminar.isPending}
        onConfirm={() => {
          if (clienteAEliminar) eliminar.mutate(clienteAEliminar);
        }}
      />
    </div>
  );
}
