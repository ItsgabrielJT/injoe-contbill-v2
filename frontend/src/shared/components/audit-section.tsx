"use client";

import { HistoryIcon } from "lucide-react";
import type { ReactNode } from "react";
import { SectionCard } from "@/shared/components/section-card";
import { aMayusculas, formatearFechaHora } from "@/shared/lib/formato";

export interface AuditSectionData {
  createdByName: string | null;
  createdAt: string | null;
  updatedByName: string | null;
  updatedAt: string | null;
  deletedByName: string | null;
  deletedAt: string | null;
}

export interface AuditSectionProps {
  audit: AuditSectionData;
  /** Permiso requerido para ver el bloque. Sin valor, no exige permiso. */
  permission?: string | string[];
}

function AuditDato({ label, value }: Readonly<{ label: string; value: ReactNode }>) {
  const content = value === null || value === undefined || value === "" ? "—" : value;
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs uppercase text-muted-foreground">{label}</dt>
      <dd className="text-sm uppercase text-foreground">{content}</dd>
    </div>
  );
}

/** Bloque AUDITORÍA del drawer: creado, actualizado y eliminado (por y en). */
export function AuditSection({ audit, permission }: Readonly<AuditSectionProps>) {
  return (
    <SectionCard dense title="AUDITORÍA" icon={HistoryIcon} permission={permission}>
      <dl className="grid gap-3 sm:grid-cols-2">
        <AuditDato label="CREADO POR" value={aMayusculas(audit.createdByName)} />
        <AuditDato label="CREADO EN" value={formatearFechaHora(audit.createdAt)} />
        <AuditDato label="ACTUALIZADO POR" value={aMayusculas(audit.updatedByName)} />
        <AuditDato label="ACTUALIZADO EN" value={formatearFechaHora(audit.updatedAt)} />
        <AuditDato label="ELIMINADO POR" value={aMayusculas(audit.deletedByName)} />
        <AuditDato label="ELIMINADO EN" value={formatearFechaHora(audit.deletedAt)} />
      </dl>
    </SectionCard>
  );
}
