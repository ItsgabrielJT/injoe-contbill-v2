"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2Icon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { SectionCard } from "@/shared/components/section-card";
import type { HomologacionProveedor, ProveedorOpcion } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import { mensajeErrorCompra } from "../hooks/use-compras";

/** Códigos de proveedor ya homologados con productos o servicios, con filtro por proveedor. */
export function HomologacionesSection() {
  const queryClient = useQueryClient();
  const [proveedor, setProveedor] = useState<ProveedorOpcion | null>(null);
  const [aEliminar, setAEliminar] = useState<HomologacionProveedor | null>(null);

  const proveedorId = proveedor?.id ?? null;
  const lista = useQuery({
    queryKey: [COMPRAS_KEY, "homologaciones", proveedorId],
    queryFn: () => comprasApi.listarHomologaciones(proveedorId),
  });

  const eliminar = useMutation({
    mutationFn: (id: number) => comprasApi.eliminarHomologacion(id),
    onSuccess: () => {
      toast.success("Homologación eliminada");
      setAEliminar(null);
      void queryClient.invalidateQueries({ queryKey: [COMPRAS_KEY, "homologaciones"] });
    },
    onError: (error) => {
      toast.error(mensajeErrorCompra(error));
      setAEliminar(null);
    },
  });

  return (
    <div className="flex flex-col gap-4">
      <SectionCard title="Homologaciones de proveedor">
        <div className="mb-4 max-w-md">
          <FormField label="Filtrar por proveedor" htmlFor="homologaciones-proveedor">
            <AsyncSelect<ProveedorOpcion>
              id="homologaciones-proveedor"
              value={proveedorId}
              selectedLabel={proveedor?.nombre ?? null}
              uppercase
              clearable
              fetcher={(search) => comprasApi.buscarProveedores(search)}
              getValue={(item) => item.id}
              getLabel={(item) => `${item.identificacion} · ${item.nombre}`}
              queryKey={[COMPRAS_KEY, "proveedores-homologaciones"]}
              placeholder="Todos los proveedores (3+ caracteres)…"
              onChange={(item) => setProveedor(item)}
            />
          </FormField>
        </div>

        {lista.isPending ? (
          <p className="text-sm text-muted-foreground">Cargando homologaciones…</p>
        ) : lista.isError ? (
          <p className="text-sm text-destructive">{mensajeErrorCompra(lista.error)}</p>
        ) : lista.data.length === 0 ? (
          <p className="text-sm text-muted-foreground">Sin homologaciones.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold">CÓDIGO PROVEEDOR</th>
                  <th className="px-2 py-2 font-semibold">NOMBRE</th>
                  <th className="px-2 py-2 font-semibold">TIPO</th>
                  <th className="px-2 py-2 font-semibold">ORIGEN</th>
                  <th className="px-2 py-2 font-semibold"><span className="sr-only">ACCIONES</span></th>
                </tr>
              </thead>
              <tbody>
                {lista.data.map((fila) => (
                  <tr key={fila.id} className="border-b border-border/60">
                    <td className="px-2 py-2 whitespace-nowrap">{fila.codigoProveedor}</td>
                    <td className="px-2 py-2">{fila.nombre}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{fila.productoId !== null ? "Producto" : "Servicio"}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{fila.origen ? fila.origen.toUpperCase() : "—"}</td>
                    <td className="px-2 py-2 text-right">
                      <AppButton variant="danger" size="sm" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => setAEliminar(fila)}>
                        Eliminar
                      </AppButton>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <AppConfirmDialog
        open={aEliminar !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setAEliminar(null);
        }}
        title="Eliminar homologación"
        description={`¿seguro que desea eliminar la homologación del código ${aEliminar?.codigoProveedor ?? ""}? La próxima importación no la sugerirá.`}
        confirmLabel="Eliminar"
        tone="danger"
        loading={eliminar.isPending}
        onConfirm={() => {
          if (aEliminar) eliminar.mutate(aEliminar.id);
        }}
      />
    </div>
  );
}
