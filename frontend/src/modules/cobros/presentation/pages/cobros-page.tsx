"use client";

import { PlusIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { PageHeader } from "@/shared/components/page-header";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { useCobroUrl } from "../hooks/use-cobro-url";
import { mensajeErrorCobro, useAccionesCobro, useDetalleCobro } from "../hooks/use-cobros";
import { AuditoriaCobrosSection } from "../sections/auditoria-cobros-section";
import { CobrosTableSection } from "../sections/cobros-table-section";
import { CobroDetalleDrawer } from "../components/cobro-detalle-drawer";
import { NuevoCobroModal } from "../components/nuevo-cobro-modal";

/** Página de COBROS: listado con filtros, drawer de detalle (ANULAR y PDF dentro) y modal NUEVO COBRO. */
export function CobrosPage() {
  const [vista, setVista] = useState<"listado" | "auditoria">("listado");
  const { cobroId, abrir, cerrar } = useCobroUrl();
  const detalle = useDetalleCobro(cobroId);
  const acciones = useAccionesCobro();
  const [nuevoAbierto, setNuevoAbierto] = useState(false);
  const [anularAbierto, setAnularAbierto] = useState(false);
  const [errorAnular, setErrorAnular] = useState<string | null>(null);
  const cobro = detalle.data;

  function confirmarAnular(motivo: string) {
    if (!cobro) return;
    setErrorAnular(null);
    acciones.anular.mutate(
      { id: cobro.id, motivo },
      {
        onSuccess: () => {
          toast.success("COBRO ANULADO");
          setAnularAbierto(false);
        },
        onError: (error) => setErrorAnular(mensajeErrorCobro(error)),
      },
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="COBROS"
        description="COBROS A CLIENTES: CUOTAS APLICADAS, FORMAS DE COBRO Y ANULACIONES."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">LISTADO</TabsTrigger>
          <TabsTrigger value="auditoria">AUDITORÍA</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <CobrosTableSection
            onAbrir={(fila) => abrir(fila.id)}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setNuevoAbierto(true)}>
                NUEVO COBRO
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaCobrosSection />
        </TabsContent>
      </Tabs>

      <CobroDetalleDrawer
        abierto={cobroId !== null}
        onCerrar={cerrar}
        cargando={detalle.isPending && cobroId !== null}
        error={detalle.isError ? mensajeErrorCobro(detalle.error) : null}
        detalle={cobro}
        onAnular={() => setAnularAbierto(true)}
      />

      <NuevoCobroModal abierto={nuevoAbierto} onCerrar={() => setNuevoAbierto(false)} />

      {cobro ? (
        <VoidReasonDialog
          open={anularAbierto}
          onOpenChange={setAnularAbierto}
          title="ANULAR COBRO"
          description={`SE ANULARÁ EL COBRO ${String(cobro.numero).padStart(9, "0")}. LAS CUOTAS RECUPERARÁN SU SALDO.`}
          confirmLabel="ANULAR"
          warning="EL COBRO QUEDA ANULADO Y VISIBLE CON EL MOTIVO, EL USUARIO Y LA FECHA."
          reasonLabel="MOTIVO DE ANULACIÓN"
          idPrefix="anular-cobro"
          loading={acciones.anular.isPending}
          error={errorAnular}
          onConfirm={confirmarAnular}
        />
      ) : null}
    </div>
  );
}
