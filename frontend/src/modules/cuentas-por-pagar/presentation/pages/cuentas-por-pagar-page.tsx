"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { PageHeader } from "@/shared/components/page-header";
import { useState } from "react";
import { AuditoriaTableSection } from "../sections/auditoria-table-section";
import { CarteraTableSection } from "../sections/cartera-table-section";
import { DocumentoCxpDrawer } from "../components/documento-cxp-drawer";
import { useDocumentoUrl } from "../hooks/use-documento-url";

/** Página de CUENTAS POR PAGAR: cartera por cuota, auditoría y drawer del documento (?doc=COM-12). */
export function CuentasPorPagarPage() {
  const [vista, setVista] = useState<"cartera" | "auditoria">("cartera");
  const { documento, abrir, cerrar } = useDocumentoUrl();

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Cuentas por pagar"
        description="Cuotas de compras y notas de venta de compra: saldos, vencimientos y cronograma."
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
      <DocumentoCxpDrawer documento={documento} onCerrar={cerrar} />
    </div>
  );
}
