"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { AppButton } from "@/shared/components/app-button";
import { PageHeader } from "@/shared/components/page-header";
import { useState } from "react";
import { AuditoriaTableSection } from "../sections/auditoria-table-section";
import { CarteraTableSection } from "../sections/cartera-table-section";
import { DocumentoCxcDrawer } from "../components/documento-cxc-drawer";
import { GenerarAnterioresModal } from "../components/generar-anteriores-modal";
import { useDocumentoUrl } from "../hooks/use-documento-url";

/** Página de CUENTAS POR COBRAR: cartera por cuota, auditoría, GENERAR CUENTAS ANTERIORES y drawer de la factura (?doc=FAC-12). */
export function CuentasPorCobrarPage() {
  const [vista, setVista] = useState<"cartera" | "auditoria">("cartera");
  const [anterioresAbierto, setAnterioresAbierto] = useState(false);
  const { documento, abrir, cerrar } = useDocumentoUrl();

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Cuentas por cobrar"
        description="Cuotas de facturas de venta: saldos, vencimientos y cronograma."
        actions={
          <AppButton variant="outline" onClick={() => setAnterioresAbierto(true)}>
            Generar cuentas anteriores
          </AppButton>
        }
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "cartera")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="cartera">Cartera</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
        </TabsList>
        <TabsContent value="cartera" className="flex min-h-0 flex-1 flex-col pt-4">
          <CarteraTableSection onAbrirDocumento={abrir} />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaTableSection />
        </TabsContent>
      </Tabs>
      <DocumentoCxcDrawer documento={documento} onCerrar={cerrar} />
      <GenerarAnterioresModal abierto={anterioresAbierto} onCerrar={() => setAnterioresAbierto(false)} />
    </div>
  );
}
