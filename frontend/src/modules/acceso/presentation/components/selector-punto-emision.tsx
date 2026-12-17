"use client";

import { useState } from "react";
import type { Empresa, PuntoEmision } from "@/modules/acceso/domain/entities";
import { AuthShell } from "./auth-shell";
import { EmissionPointPicker } from "./emission-point-picker";

interface SelectorPuntoEmisionProps {
  empresas: Empresa[];
  onSelect: (punto: PuntoEmision) => void;
  cargando?: boolean;
}

/** Selección del punto de emisión con el que se abre la sesión. */
export function SelectorPuntoEmision({ empresas, onSelect, cargando }: SelectorPuntoEmisionProps) {
  const [pendingPointId, setPendingPointId] = useState<number | null>(null);
  const total = empresas.reduce((acumulado, empresa) => acumulado + empresa.puntosEmision.length, 0);

  return (
    <AuthShell variant="pick">
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="mt-2 mb-5 shrink-0">
          <p className="mb-1.5 text-xs font-semibold tracking-[0.04em] text-primary uppercase">INJOE CONTBILL</p>
          <h1 className="mb-2 font-heading text-[clamp(28px,2.8vw,38px)] leading-[1.15] font-bold tracking-[-0.02em] text-foreground uppercase">
            ELIGE DÓNDE TRABAJAR
          </h1>
          <p className="max-w-[56ch] text-sm text-muted-foreground uppercase">
            {total === 1
              ? "TIENES UN PUNTO DE EMISIÓN ASIGNADO."
              : `TIENES ${total} PUNTOS DE EMISIÓN ASIGNADOS.`}{" "}
            SELECCIONA EL PUNTO CON EL QUE VAS A OPERAR.
          </p>
        </div>

        <EmissionPointPicker
          companies={empresas}
          pendingPointId={pendingPointId}
          disabled={cargando === true || pendingPointId !== null}
          onSelect={(punto) => {
            setPendingPointId(punto.id);
            onSelect(punto);
          }}
        />
      </div>
    </AuthShell>
  );
}
