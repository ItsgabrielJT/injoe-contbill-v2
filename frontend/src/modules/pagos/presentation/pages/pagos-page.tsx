"use client";

import { PlusIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { PageHeader } from "@/shared/components/page-header";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { usePagoUrl } from "../hooks/use-pago-url";
import { mensajeErrorPago, useAccionesPago, useDetallePago } from "../hooks/use-pagos";
import { AuditoriaPagosSection } from "../sections/auditoria-pagos-section";
import { PagosTableSection } from "../sections/pagos-table-section";
import { PagoDetalleDrawer } from "../components/pago-detalle-drawer";
import { NuevoPagoModal } from "../components/nuevo-pago-modal";

/** Página de PAGOS: listado con filtros, drawer de detalle (ANULAR y PDF dentro) y modal NUEVO PAGO. */
export function PagosPage() {
  const [vista, setVista] = useState<"listado" | "auditoria">("listado");
  const { pagoId, abrir, cerrar } = usePagoUrl();
  const detalle = useDetallePago(pagoId);
  const acciones = useAccionesPago();
  const [nuevoAbierto, setNuevoAbierto] = useState(false);
  const [anularAbierto, setAnularAbierto] = useState(false);
  const [errorAnular, setErrorAnular] = useState<string | null>(null);
  const pago = detalle.data;

  function confirmarAnular(motivo: string) {
    if (!pago) return;
    setErrorAnular(null);
    acciones.anular.mutate(
      { id: pago.id, motivo },
      {
        onSuccess: () => {
          toast.success("PAGO ANULADO");
          setAnularAbierto(false);
        },
        onError: (error) => setErrorAnular(mensajeErrorPago(error)),
      },
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="PAGOS"
        description="PAGOS A PROVEEDORES: CUOTAS APLICADAS, FORMAS DE PAGO Y ANULACIONES."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">LISTADO</TabsTrigger>
          <TabsTrigger value="auditoria">AUDITORÍA</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <PagosTableSection
            onAbrir={(fila) => abrir(fila.id)}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setNuevoAbierto(true)}>
                NUEVO PAGO
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaPagosSection />
        </TabsContent>
      </Tabs>

      <PagoDetalleDrawer
        abierto={pagoId !== null}
        onCerrar={cerrar}
        cargando={detalle.isPending && pagoId !== null}
        error={detalle.isError ? mensajeErrorPago(detalle.error) : null}
        detalle={pago}
        onAnular={() => setAnularAbierto(true)}
      />

      <NuevoPagoModal abierto={nuevoAbierto} onCerrar={() => setNuevoAbierto(false)} />

      {pago ? (
        <VoidReasonDialog
          open={anularAbierto}
          onOpenChange={setAnularAbierto}
          title="ANULAR PAGO"
          description={`SE ANULARÁ EL PAGO ${String(pago.numero).padStart(9, "0")}. LAS CUOTAS RECUPERARÁN SU SALDO.`}
          confirmLabel="ANULAR"
          warning="EL PAGO QUEDA ANULADO Y VISIBLE CON EL MOTIVO, EL USUARIO Y LA FECHA."
          reasonLabel="MOTIVO DE ANULACIÓN"
          idPrefix="anular-pago"
          loading={acciones.anular.isPending}
          error={errorAnular}
          onConfirm={confirmarAnular}
        />
      ) : null}
    </div>
  );
}
