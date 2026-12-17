"use client";

import { useState } from "react";
import { PageHeader } from "@/shared/components/page-header";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import { Switch } from "@/shared/components/ui/switch";
import type { TipoTercero } from "../../domain/entities";
import { hoyLocal } from "../../domain/fechas";
import { tituloResumen } from "../../domain/status";
import { EstadoCuentaDrawer } from "../components/estado-cuenta-drawer";
import { useTerceroUrl } from "../hooks/use-tercero-url";
import { ResumenTableSection } from "../sections/resumen-table-section";

interface ResumenCarteraPageProps {
  tipo: TipoTercero;
}

/** Página RESUMEN CARTERA de CLIENTES o PROVEEDORES: saldos por tercero a una fecha de corte y drawer de ESTADO DE CUENTA (?tercero=12). */
export function ResumenCarteraPage({ tipo }: Readonly<ResumenCarteraPageProps>) {
  const [fechaCorte, setFechaCorte] = useState(hoyLocal);
  const [soloConSaldo, setSoloConSaldo] = useState(true);
  const { terceroId, abrir, cerrar } = useTerceroUrl();

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 uppercase">
      <PageHeader
        title={tituloResumen(tipo)}
        description="SALDOS, VENCIMIENTOS Y ESTADO DE CUENTA POR TERCERO A LA FECHA DE CORTE."
      />
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="resumen-fecha-corte">FECHA DE CORTE</Label>
          <Input
            id="resumen-fecha-corte"
            type="date"
            className="w-44"
            value={fechaCorte}
            onChange={(evento) => setFechaCorte(evento.target.value)}
          />
        </div>
        <div className="flex items-center gap-2 pb-2">
          <Switch id="resumen-solo-con-saldo" checked={soloConSaldo} onCheckedChange={(valor) => setSoloConSaldo(valor)} />
          <Label htmlFor="resumen-solo-con-saldo">SOLO CON SALDO</Label>
        </div>
      </div>
      <div className="flex min-h-0 flex-1 flex-col">
        <ResumenTableSection tipo={tipo} fechaCorte={fechaCorte} soloConSaldo={soloConSaldo} onVerEstado={abrir} />
      </div>
      <EstadoCuentaDrawer tipo={tipo} terceroId={terceroId} onCerrar={cerrar} />
    </div>
  );
}
