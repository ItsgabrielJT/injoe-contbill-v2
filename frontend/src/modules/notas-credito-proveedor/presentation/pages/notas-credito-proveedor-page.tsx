"use client";

import { PlusIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { PageHeader } from "@/shared/components/page-header";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import type { AsignacionNc } from "../../domain/entities";
import { useNcUrl } from "../hooks/use-nc-url";
import { mensajeErrorNc, useAccionesNc, useCompraNc, useDetalleNc } from "../hooks/use-notas-credito";
import { AuditoriaNotasCreditoSection } from "../sections/auditoria-nc-section";
import { NotasCreditoTableSection } from "../sections/notas-credito-table-section";
import { NcDetalleDrawer } from "../components/nc-detalle-drawer";
import { NuevaNotaCreditoModal } from "../components/nueva-nota-credito-modal";
import { ReasignarNcModal } from "../components/reasignar-nc-modal";

/** Página de NOTAS DE CRÉDITO PROVEEDOR: listado, drawer de detalle (acciones dentro) y modal de alta y edición. */
export function NotasCreditoProveedorPage() {
  const [vista, setVista] = useState<"listado" | "auditoria">("listado");
  const { ncId, abrir, cerrar } = useNcUrl();
  const detalle = useDetalleNc(ncId);
  const nc = detalle.data;

  const [modalAbierto, setModalAbierto] = useState(false);
  const [idEditado, setIdEditado] = useState<number | null>(null);
  const detalleEditado = useDetalleNc(idEditado);
  const [procesarAbierto, setProcesarAbierto] = useState(false);
  const [reasignarAbierto, setReasignarAbierto] = useState(false);
  const [errorReasignar, setErrorReasignar] = useState<string | null>(null);
  const [anularAbierto, setAnularAbierto] = useState(false);
  const [errorAnular, setErrorAnular] = useState<string | null>(null);
  const [eliminarFila, setEliminarFila] = useState<{ id: number; numero: string } | null>(null);

  const cuotasCompra = useCompraNc(nc ? nc.compra.id : null);
  const acciones = useAccionesNc();

  function editar(id: number) {
    setIdEditado(id);
    setModalAbierto(true);
  }

  function cerrarModal() {
    setModalAbierto(false);
    setIdEditado(null);
  }

  function confirmarProcesar() {
    if (!nc) return;
    acciones.procesar.mutate(nc.id, {
      onSuccess: () => {
        toast.success("Nota de crédito procesada");
        setProcesarAbierto(false);
      },
      onError: (error) => {
        toast.error(mensajeErrorNc(error));
        setProcesarAbierto(false);
      },
    });
  }

  function confirmarReasignar(asignaciones: AsignacionNc[]) {
    if (!nc) return;
    setErrorReasignar(null);
    acciones.reasignar.mutate(
      { id: nc.id, asignaciones },
      {
        onSuccess: () => {
          toast.success("Cuotas reasignadas");
          setReasignarAbierto(false);
        },
        onError: (error) => setErrorReasignar(mensajeErrorNc(error)),
      },
    );
  }

  function confirmarAnular(motivo: string) {
    if (!nc) return;
    setErrorAnular(null);
    acciones.anular.mutate(
      { id: nc.id, motivo },
      {
        onSuccess: () => {
          toast.success("Nota de crédito anulada");
          setAnularAbierto(false);
        },
        onError: (error) => setErrorAnular(mensajeErrorNc(error)),
      },
    );
  }

  function confirmarEliminar() {
    if (!eliminarFila) return;
    const id = eliminarFila.id;
    acciones.eliminar.mutate(id, {
      onSuccess: () => {
        toast.success("Borrador eliminado");
        setEliminarFila(null);
        if (ncId === id) cerrar();
      },
      onError: (error) => {
        toast.error(mensajeErrorNc(error));
        setEliminarFila(null);
      },
    });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Notas de crédito proveedor"
        description="N/C sobre compras procesadas: valoradas o por devolución, con reasignación de cuotas y anulación."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">Listado</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <NotasCreditoTableSection
            onAbrir={(fila) => abrir(fila.id)}
            onEditar={(fila) => editar(fila.id)}
            onEliminar={(fila) => setEliminarFila({ id: fila.id, numero: fila.numero })}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setModalAbierto(true)}>
                Nueva N/C
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaNotasCreditoSection />
        </TabsContent>
      </Tabs>

      <NcDetalleDrawer
        abierto={ncId !== null}
        onCerrar={cerrar}
        cargando={detalle.isPending && ncId !== null}
        error={detalle.isError ? mensajeErrorNc(detalle.error) : null}
        detalle={nc}
        onEditar={() => {
          if (nc) {
            cerrar();
            editar(nc.id);
          }
        }}
        onProcesar={() => setProcesarAbierto(true)}
        onReasignar={() => {
          setErrorReasignar(null);
          setReasignarAbierto(true);
        }}
        onAnular={() => setAnularAbierto(true)}
        onEliminar={() => {
          if (nc) setEliminarFila({ id: nc.id, numero: nc.numero });
        }}
      />

      <NuevaNotaCreditoModal
        abierto={modalAbierto && (idEditado === null || detalleEditado.data !== undefined)}
        onCerrar={cerrarModal}
        detalle={idEditado !== null ? (detalleEditado.data ?? null) : null}
        onGuardada={(id) => abrir(id)}
      />

      {nc ? (
        <>
          <AppConfirmDialog
            open={procesarAbierto}
            onOpenChange={(siguiente) => {
              if (!siguiente) setProcesarAbierto(false);
            }}
            title={`Procesar N/C ${nc.numero}`}
            description="Al procesar se aplica la nota a las cuotas de la compra. en devolución también salen los productos de bodega."
            confirmLabel="Procesar"
            loading={acciones.procesar.isPending}
            onConfirm={confirmarProcesar}
          />
          {reasignarAbierto ? (
            <ReasignarNcModal
              abierto={reasignarAbierto}
              onCerrar={() => setReasignarAbierto(false)}
              detalle={nc}
              cuotasCompra={cuotasCompra.data?.cuotas ?? []}
              cargandoCuotas={cuotasCompra.isPending}
              guardando={acciones.reasignar.isPending}
              error={errorReasignar}
              onConfirmar={confirmarReasignar}
            />
          ) : null}
          <VoidReasonDialog
            open={anularAbierto}
            onOpenChange={setAnularAbierto}
            title="Anular N/C"
            description={`Se anulará la N/C ${nc.numero}. Si es devolución se revertirá la salida de inventario y las cuotas recuperan su saldo.`}
            confirmLabel="Anular"
            warning="No se puede anular si la compra ya está anulada."
            reasonLabel="Motivo de anulación"
            idPrefix="anular-nota-credito"
            loading={acciones.anular.isPending}
            error={errorAnular}
            onConfirm={confirmarAnular}
          />
        </>
      ) : null}

      <AppConfirmDialog
        open={eliminarFila !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setEliminarFila(null);
        }}
        title="Eliminar borrador"
        description={`¿seguro que desea eliminar el borrador ${eliminarFila?.numero ?? ""}? El registro dejará de listarse.`}
        confirmLabel="Eliminar"
        tone="danger"
        loading={acciones.eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}
