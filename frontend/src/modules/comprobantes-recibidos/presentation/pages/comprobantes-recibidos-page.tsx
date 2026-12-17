"use client";

import { useState } from "react";
import { PageHeader } from "@/shared/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { ComprobantesAuditoriaSection } from "../sections/comprobantes-auditoria-section";
import { ComprobantesTableSection } from "../sections/comprobantes-table-section";

type Vista = "comprobantes" | "auditoria";

/** Página de comprobantes recibidos: pestañas Comprobantes y Auditoría. */
export function ComprobantesRecibidosPage() {
  const [vista, setVista] = useState<Vista>("comprobantes");

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Comprobantes recibidos"
        description="Facturas de compra recibidas del SRI: carga, homologación de ítems con productos o servicios, y envío a Compras como borrador."
      />
      <Tabs
        value={vista}
        onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "comprobantes")}
        className="flex min-h-0 flex-1 flex-col gap-4"
      >
        <TabsList>
          <TabsTrigger value="comprobantes">Comprobantes</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
        </TabsList>
        <TabsContent value="comprobantes" className="flex min-h-0 flex-1 flex-col pt-4">
          <ComprobantesTableSection />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <ComprobantesAuditoriaSection />
        </TabsContent>
      </Tabs>
    </div>
  );
}
