"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PlusIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { BuscadorMultiple } from "@/modules/inventario/presentation/components/buscador-select";
import { PreciosProveedorPanel } from "@/modules/proveedores";
import type { Servicio } from "@/modules/servicios/domain/entities";
import { SERVICIOS_KEY } from "@/modules/servicios/domain/query-keys";
import { eliminarServicio, listarServicios } from "@/modules/servicios/infrastructure/servicios-api";
import { ServicioFormModal } from "@/modules/servicios/presentation/modals/servicio-form-modal";
import { ServicioDetalleDrawer } from "@/modules/servicios/presentation/sections/servicio-detail-drawer";
import { ServiciosTableSection } from "@/modules/servicios/presentation/sections/servicios-table-section";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { PageHeader } from "@/shared/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { listarTodasLasPaginas } from "@/shared/lib/listar-todas-las-paginas";

function formatoPrecio(valor: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(valor);
}

/** Página de servicios: pestaña Servicios (listado, detalle y modal) y pestaña Proveedores (costos por servicio). */
export function ServiciosPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const [vista, setVista] = useState<"servicios" | "proveedores">("servicios");
  const [servicioDetalle, setServicioDetalle] = useState<Servicio | null>(null);
  const [formAbierto, setFormAbierto] = useState(false);
  const [servicioEdicion, setServicioEdicion] = useState<Servicio | null>(null);
  const [servicioAEliminar, setServicioAEliminar] = useState<Servicio | null>(null);
  const [catalogoCostos, setCatalogoCostos] = useState<Servicio[]>([]);
  const [idsCostos, setIdsCostos] = useState<number[]>([]);

  useEffect(() => {
    if (vista !== "proveedores" || !token) return;
    void listarTodasLasPaginas((page, size) => listarServicios(token, { page, size, activo: true }))
      .then((data) => setCatalogoCostos(data))
      .catch((err) => toast.error(isApiError(err) ? err.message : "No se pudieron cargar los servicios"));
  }, [vista, token, puntoActivo?.id]);

  const abrirDetalle = useCallback((fila: Servicio) => setServicioDetalle(fila), []);

  const abrirEdicion = useCallback((fila: Servicio) => {
    setServicioDetalle(null);
    setServicioEdicion(fila);
    setFormAbierto(true);
  }, []);

  const pedirEliminar = useCallback((fila: Servicio) => setServicioAEliminar(fila), []);

  const eliminar = useMutation({
    mutationFn: (servicio: Servicio) => eliminarServicio(token, servicio.id),
    onSuccess: (_, servicio) => {
      toast.success("Servicio eliminado");
      void queryClient.invalidateQueries({ queryKey: [SERVICIOS_KEY] });
      setServicioAEliminar(null);
      setServicioDetalle((actual) => (actual?.id === servicio.id ? null : actual));
    },
    onError: (error) => {
      toast.error(isApiError(error) ? error.message : "No se pudo eliminar el servicio");
    },
  });

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Servicios" description="Catálogo de servicios del punto activo. El precio se registra en USD." />

      <Tabs
        value={vista}
        onValueChange={(valor) => setVista(valor === "proveedores" ? "proveedores" : "servicios")}
        className="flex min-h-0 flex-1 flex-col gap-4"
      >
        <TabsList>
          <TabsTrigger value="servicios">Servicios</TabsTrigger>
          <TabsTrigger value="proveedores">Proveedores</TabsTrigger>
        </TabsList>

        <TabsContent value="servicios" className="flex min-h-0 flex-1 flex-col pt-4">
          <ServiciosTableSection
            onAbrir={abrirDetalle}
            onEditar={abrirEdicion}
            onEliminar={pedirEliminar}
            toolbarActions={
              <AppButton
                leftIcon={<PlusIcon className="h-4 w-4" />}
                onClick={() => {
                  setServicioEdicion(null);
                  setFormAbierto(true);
                }}
              >
                Nuevo servicio
              </AppButton>
            }
          />
        </TabsContent>

        <TabsContent value="proveedores" className="flex min-h-0 flex-1 flex-col pt-4">
          <div className="space-y-4">
            <div className="max-w-xl">
              <p className="mb-1 text-sm font-medium">Servicios</p>
              <BuscadorMultiple
                opciones={catalogoCostos.map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}`, extra: formatoPrecio(item.precioVenta) }))}
                valores={idsCostos}
                onChange={setIdsCostos}
                placeholder="Buscar y agregar servicios para ver sus costos"
              />
            </div>
            <PreciosProveedorPanel
              token={token}
              tipo="servicio"
              items={idsCostos
                .map((id) => catalogoCostos.find((item) => item.id === id))
                .filter((item): item is Servicio => Boolean(item))
                .map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}` }))}
            />
          </div>
        </TabsContent>
      </Tabs>

      <ServicioDetalleDrawer
        abierto={servicioDetalle !== null}
        servicio={servicioDetalle}
        onCerrar={() => setServicioDetalle(null)}
        onEditar={abrirEdicion}
        onEliminar={pedirEliminar}
      />

      <ServicioFormModal
        abierto={formAbierto}
        servicio={servicioEdicion}
        onCerrar={() => {
          setFormAbierto(false);
          setServicioEdicion(null);
        }}
      />

      <AppConfirmDialog
        open={servicioAEliminar !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setServicioAEliminar(null);
        }}
        title="Eliminar servicio"
        description={
          servicioAEliminar
            ? `Se eliminará ${servicioAEliminar.nombre} (${servicioAEliminar.codigo}). Esta acción no se puede deshacer.`
            : "Esta acción no se puede deshacer."
        }
        confirmLabel="Eliminar servicio"
        tone="danger"
        loading={eliminar.isPending}
        onConfirm={() => {
          if (servicioAEliminar) eliminar.mutate(servicioAEliminar);
        }}
      />
    </div>
  );
}
