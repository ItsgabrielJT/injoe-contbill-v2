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
        toast.success("NOTA DE CRÉDITO PROCESADA");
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
          toast.success("CUOTAS REASIGNADAS");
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
          toast.success("NOTA DE CRÉDITO ANULADA");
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
        toast.success("BORRADOR ELIMINADO");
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
        title="NOTAS DE CRÉDITO PROVEEDOR"
        description="N/C SOBRE COMPRAS PROCESADAS: VALORADAS O POR DEVOLUCIÓN, CON REASIGNACIÓN DE CUOTAS Y ANULACIÓN."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">LISTADO</TabsTrigger>
          <TabsTrigger value="auditoria">AUDITORÍA</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <NotasCreditoTableSection
            onAbrir={(fila) => abrir(fila.id)}
            onEditar={(fila) => editar(fila.id)}
            onEliminar={(fila) => setEliminarFila({ id: fila.id, numero: fila.numero })}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setModalAbierto(true)}>
                NUEVA N/C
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
            title={`PROCESAR N/C ${nc.numero}`}
            description="AL PROCESAR SE APLICA LA NOTA A LAS CUOTAS DE LA COMPRA. EN DEVOLUCIÓN TAMBIÉN SALEN LOS PRODUCTOS DE BODEGA."
            confirmLabel="PROCESAR"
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
            title="ANULAR N/C"
            description={`SE ANULARÁ LA N/C ${nc.numero}. SI ES DEVOLUCIÓN SE REVERTIRÁ LA SALIDA DE INVENTARIO Y LAS CUOTAS RECUPERAN SU SALDO.`}
            confirmLabel="ANULAR"
            warning="NO SE PUEDE ANULAR SI LA COMPRA YA ESTÁ ANULADA."
            reasonLabel="MOTIVO DE ANULACIÓN"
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
        title="ELIMINAR BORRADOR"
        description={`¿SEGURO QUE DESEA ELIMINAR EL BORRADOR ${eliminarFila?.numero ?? ""}? EL REGISTRO DEJARÁ DE LISTARSE.`}
        confirmLabel="ELIMINAR"
        tone="danger"
        loading={acciones.eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}
