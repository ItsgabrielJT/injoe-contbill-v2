"use client";

import { useQueryClient } from "@tanstack/react-query";
import { PlusIcon } from "lucide-react";
import { Suspense, useMemo, useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { PageHeader } from "@/shared/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas } from "@/shared/lib/formato";
import { normalizeEcPhone } from "@/shared/lib/phone";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { GruposProveedorPanel, gruposProveedorApi, useListaCatalogo } from "@/modules/catalogos";
import type { Proveedor, ProveedorInput } from "@/modules/proveedores/domain/entities";
import { PROVEEDORES_KEY } from "@/modules/proveedores/domain/query-keys";
import {
  actualizarProveedor,
  cambiarEstadoProveedor,
  crearProveedor,
  eliminarProveedor,
} from "@/modules/proveedores/infrastructure/proveedores-api";
import { ProveedorFormModal, type ProveedorFormValues } from "@/modules/proveedores/presentation/modals/proveedor-form-modal";
import { ProveedorDetailDrawer } from "@/modules/proveedores/presentation/sections/proveedor-detail-drawer";
import { ProveedoresTableSection } from "@/modules/proveedores/presentation/sections/proveedores-table-section";

/** Acción que espera confirmación: eliminar o cambiar estado (activar/desactivar). */
type AccionPendiente = { tipo: "eliminar" | "estado"; proveedor: Proveedor };

function textosPendiente(pendiente: AccionPendiente | null) {
  if (!pendiente) return { titulo: "", descripcion: "", confirmar: "Confirmar" };
  const nombre = aMayusculas(pendiente.proveedor.nombres) ?? "";
  if (pendiente.tipo === "eliminar") {
    return { titulo: "Eliminar proveedor", descripcion: `¿Eliminar a ${nombre}?`, confirmar: "Eliminar" };
  }
  const activar = !pendiente.proveedor.activo;
  return {
    titulo: activar ? "Activar proveedor" : "Desactivar proveedor",
    descripcion: `¿${activar ? "Activar" : "Desactivar"} a ${nombre}?`,
    confirmar: activar ? "Activar" : "Desactivar",
  };
}

/** Página de proveedores: listado con filtros, drawer de detalle (acciones dentro) y modal de alta/edición. */
export function ProveedoresPage() {
  const queryClient = useQueryClient();
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const [vista, setVista] = useState<"proveedores" | "grupos">("proveedores");
  const [detalle, setDetalle] = useState<Proveedor | null>(null);
  const [modalAbierto, setModalAbierto] = useState(false);
  const [edicion, setEdicion] = useState<Proveedor | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [pendiente, setPendiente] = useState<AccionPendiente | null>(null);
  const [procesando, setProcesando] = useState(false);
  const grupos = useListaCatalogo(gruposProveedorApi, true);
  const opcionesGrupos = useMemo(
    () => (grupos.data ?? []).map((grupo) => ({ value: grupo.id, label: grupo.nombre })),
    [grupos.data],
  );
  const textos = textosPendiente(pendiente);

  function refrescarListado() {
    void queryClient.invalidateQueries({ queryKey: [PROVEEDORES_KEY] });
  }

  function abrirNuevo() {
    setEdicion(null);
    setModalAbierto(true);
  }

  function abrirEdicion(proveedor: Proveedor) {
    setDetalle(null);
    setEdicion(proveedor);
    setModalAbierto(true);
  }

  function pedirEliminar(proveedor: Proveedor) {
    setDetalle(null);
    setPendiente({ tipo: "eliminar", proveedor });
  }

  async function guardar(values: ProveedorFormValues) {
    setGuardando(true);
    try {
      const body: ProveedorInput = {
        identificacion: values.identificacion,
        nombres: aMayusculas(values.nombres.trim()) ?? "",
        tipo_persona: values.tipo_persona,
        razon_social: aMayusculas(values.razon_social.trim()) || null,
        direccion: aMayusculas(values.direccion.trim()) || null,
        telefono: values.telefono.trim() === "" ? null : normalizeEcPhone(values.telefono),
        correo: values.correo.trim() || null,
        provincia_codigo: values.provincia_codigo,
        canton_codigo: values.canton_codigo,
        parroquia_codigo: values.parroquia_codigo,
        tipos_retencion_ids: values.tipos_retencion_ids,
        notas: aMayusculas(values.notas.trim()) || null,
        activo: values.activo,
        grupo_proveedor_id: values.grupo_proveedor_id,
      };
      if (edicion) {
        await actualizarProveedor(token, edicion.id, body);
        toast.success("Proveedor actualizado");
      } else {
        await crearProveedor(token, body);
        toast.success("Proveedor creado");
      }
      setModalAbierto(false);
      setEdicion(null);
      refrescarListado();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "No se pudo guardar el proveedor");
    } finally {
      setGuardando(false);
    }
  }

  async function confirmarAccion() {
    if (!pendiente) return;
    const { tipo, proveedor } = pendiente;
    setProcesando(true);
    try {
      if (tipo === "estado") {
        const actualizado = await cambiarEstadoProveedor(token, proveedor.id, !proveedor.activo);
        toast.success(actualizado.activo ? "Proveedor activado" : "Proveedor desactivado");
        setDetalle((actual) => (actual?.id === actualizado.id ? actualizado : actual));
      } else {
        await eliminarProveedor(token, proveedor.id);
        toast.success("Proveedor eliminado");
        setDetalle((actual) => (actual?.id === proveedor.id ? null : actual));
      }
      setPendiente(null);
      refrescarListado();
    } catch (err) {
      const mensaje = tipo === "estado" ? "No se pudo cambiar el estado del proveedor" : "No se pudo eliminar el proveedor";
      toast.error(err instanceof ApiError ? err.message : mensaje);
      setPendiente(null);
    } finally {
      setProcesando(false);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Proveedores" description="Maestro de compras. El RUC y el nombre bastan para registrar." />
      <Tabs
        value={vista}
        onValueChange={(valor) => setVista(valor === "grupos" ? "grupos" : "proveedores")}
        className="flex min-h-0 flex-1 flex-col gap-4"
      >
        <TabsList>
          <TabsTrigger value="proveedores">Proveedores</TabsTrigger>
          <TabsTrigger value="grupos">Grupos de proveedor</TabsTrigger>
        </TabsList>
        <TabsContent value="proveedores" className="flex min-h-0 flex-1 flex-col pt-4">
          <ProveedoresTableSection
            onAbrir={(fila) => setDetalle(fila)}
            onEditar={abrirEdicion}
            onEliminar={pedirEliminar}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={abrirNuevo}>
                Nuevo proveedor
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="grupos" className="flex min-h-0 flex-1 flex-col pt-4">
          <Suspense fallback={null}>
            <GruposProveedorPanel />
          </Suspense>
        </TabsContent>
      </Tabs>

      <ProveedorDetailDrawer
        proveedor={detalle}
        cambiandoEstado={procesando}
        onCerrar={() => setDetalle(null)}
        onEditar={abrirEdicion}
        onCambiarEstado={(proveedor) => setPendiente({ tipo: "estado", proveedor })}
        onEliminar={pedirEliminar}
      />

      <ProveedorFormModal
        abierto={modalAbierto}
        proveedor={edicion}
        grupos={opcionesGrupos}
        cargando={guardando}
        onClose={() => setModalAbierto(false)}
        onSubmit={guardar}
      />

      <AppConfirmDialog
        open={pendiente !== null}
        onOpenChange={(abierto) => {
          if (!abierto && !procesando) setPendiente(null);
        }}
        title={textos.titulo}
        description={textos.descripcion}
        confirmLabel={textos.confirmar}
        tone={pendiente?.tipo === "eliminar" ? "danger" : "default"}
        loading={procesando}
        onConfirm={() => void confirmarAccion()}
      />
    </div>
  );
}
