"use client";

import { useState } from "react";
import { ArrowRight, ChevronDown, Loader2, MapPin, Search } from "lucide-react";
import type { Empresa, PuntoEmision } from "@/modules/acceso/domain/entities";
import { cn } from "@/shared/lib/utils";

interface EmissionPointPickerProps {
  companies: Empresa[];
  pendingPointId: number | null;
  disabled: boolean;
  onSelect: (point: PuntoEmision) => void;
}

/** Quita acentos y pasa a minúsculas para comparar búsquedas. */
function normalizeText(value: string): string {
  return value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

/** Acordeón de empresas con sus puntos de emisión. Una empresa abierta a la vez. */
export function EmissionPointPicker({ companies, pendingPointId, disabled, onSelect }: EmissionPointPickerProps) {
  const [openCompanyId, setOpenCompanyId] = useState<number | null>(companies[0]?.id ?? null);
  const [query, setQuery] = useState("");

  const normalizedQuery = normalizeText(query.trim());
  const visibleCompanies =
    normalizedQuery === ""
      ? companies
      : companies.filter((company) => normalizeText(`${company.nombre} ${company.ruc}`).includes(normalizedQuery));
  const hasNoMatches = normalizedQuery !== "" && visibleCompanies.length === 0;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {companies.length > 1 ? (
        <div className="relative mb-4 shrink-0">
          <Search className="pointer-events-none absolute top-1/2 left-[18px] size-[18px] -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="BUSCAR EMPRESA O RUC"
            aria-label="Buscar empresa o RUC"
            autoComplete="off"
            className="h-12 w-full rounded-full border-[1.5px] border-border bg-card-2 pr-[18px] pl-[46px] text-sm text-foreground uppercase transition-colors outline-none placeholder:text-muted-foreground focus:border-primary"
          />
        </div>
      ) : null}

      <div className="flex min-h-0 flex-1 flex-col gap-3 pr-1 min-[900px]:overflow-y-auto">
        {visibleCompanies.map((company) => (
          <CompanyAccordion
            key={company.id}
            company={company}
            open={openCompanyId === company.id}
            onToggle={() => setOpenCompanyId((current) => (current === company.id ? null : company.id))}
            pendingPointId={pendingPointId}
            disabled={disabled}
            onSelect={onSelect}
          />
        ))}

        {hasNoMatches ? (
          <p className="px-3 py-8 text-center text-sm text-muted-foreground uppercase">NO ENCONTRAMOS EMPRESAS CON ESE CRITERIO.</p>
        ) : null}
      </div>
    </div>
  );
}

interface CompanyAccordionProps {
  company: Empresa;
  open: boolean;
  onToggle: () => void;
  pendingPointId: number | null;
  disabled: boolean;
  onSelect: (point: PuntoEmision) => void;
}

function CompanyAccordion({ company, open, onToggle, pendingPointId, disabled, onSelect }: CompanyAccordionProps) {
  const headId = `company-head-${company.id}`;
  const panelId = `company-panel-${company.id}`;
  const pointCount = company.puntosEmision.length;

  return (
    <div className={cn("shrink-0 rounded-[20px] border-[1.5px] bg-card transition-[border-color,box-shadow] duration-200 hover:border-primary/40", open ? "border-primary ring-4 ring-primary-soft" : "border-border")}>
      <button
        type="button"
        id={headId}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={onToggle}
        className="flex w-full cursor-pointer items-center gap-3.5 rounded-[20px] px-[18px] py-4 text-left focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
      >
        <span className="grid size-12 flex-none place-items-center rounded-[14px] bg-primary-soft font-heading text-base font-bold text-primary">
          {company.nombre.trim().charAt(0).toUpperCase()}
        </span>
        <span className="min-w-0 flex-1">
          <span className="line-clamp-2 block font-heading text-base leading-[1.25] font-semibold text-foreground uppercase">
            {company.nombre}
          </span>
          <span className="mt-0.5 block text-xs text-muted-foreground uppercase">
            RUC {company.ruc} · {pointCount} {pointCount === 1 ? "PUNTO DE EMISIÓN" : "PUNTOS DE EMISIÓN"}
          </span>
        </span>
        <ChevronDown
          className={cn("size-5 shrink-0 text-muted-foreground transition-transform duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)]", open && "rotate-180")}
          aria-hidden="true"
        />
      </button>

      <div
        id={panelId}
        role="region"
        aria-labelledby={headId}
        inert={!open}
        className={cn(
          "grid transition-[grid-template-rows] duration-[400ms] ease-[cubic-bezier(0.2,0.8,0.2,1)]",
          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]",
        )}
      >
        <div className="min-h-0 overflow-hidden">
          <div className="flex flex-col gap-0.5 border-t border-border px-2.5 pt-2.5 pb-2.5">
            {company.puntosEmision.map((point) => (
              <PointButton
                key={point.id}
                point={point}
                isPending={pendingPointId === point.id}
                isOtherPending={pendingPointId !== null && pendingPointId !== point.id}
                disabled={disabled}
                onClick={() => onSelect(point)}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

interface PointButtonProps {
  point: PuntoEmision;
  isPending: boolean;
  isOtherPending: boolean;
  disabled: boolean;
  onClick: () => void;
}

function PointButton({ point, isPending, isOtherPending, disabled, onClick }: PointButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "group flex w-full items-center gap-3 rounded-[14px] px-3.5 py-3 text-left text-foreground transition-[background-color,opacity] duration-200 hover:bg-primary-soft focus-visible:bg-primary-soft focus-visible:outline-none disabled:cursor-default disabled:hover:bg-transparent",
        isPending && "bg-primary-soft",
        isOtherPending && "opacity-50",
      )}
    >
      {isPending ? (
        <span className="flex items-center gap-2.5 text-sm font-medium text-primary uppercase">
          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
          ABRIENDO…
        </span>
      ) : (
        <>
          <MapPin className="size-[18px] shrink-0 text-primary" aria-hidden="true" />
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-medium uppercase">
              {point.codigo} · {point.nombre}
            </span>
            {point.direccion ? (
              <span className="mt-0.5 line-clamp-2 block text-xs leading-snug text-muted-foreground uppercase">{point.direccion}</span>
            ) : null}
          </span>
          <ArrowRight
            className="size-4 shrink-0 -translate-x-1 text-primary opacity-0 transition-[opacity,transform] duration-200 group-hover:translate-x-0 group-hover:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:opacity-100"
            aria-hidden="true"
          />
        </>
      )}
    </button>
  );
}
