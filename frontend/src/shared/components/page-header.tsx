import type { ReactNode } from "react";
import { cn } from "@/shared/lib/utils";

export interface PageHeaderProps {
  title: string;
  /** Descripción de una línea; se trunca con "…" y el tooltip muestra el texto completo. */
  description?: string;
  /** Controles de la derecha, normalmente TabsList variant="pill". */
  actions?: ReactNode;
  className?: string;
}

/** Encabezado compacto de módulo: título + descripción a la izquierda y acciones (pestañas) a la derecha. */
export function PageHeader({ title, description, actions, className }: PageHeaderProps) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-none flex-wrap items-center justify-between gap-x-4 gap-y-2 min-[900px]:flex-nowrap",
        className,
      )}
    >
      <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-y-1 min-[900px]:flex-nowrap">
        <h1 className="font-heading text-xl font-bold tracking-tight whitespace-nowrap uppercase">{title}</h1>
        {description ? (
          <p
            title={description}
            className="min-w-0 truncate text-[13px] uppercase text-muted-foreground max-[899px]:basis-full min-[900px]:ml-3 min-[900px]:border-l min-[900px]:border-border min-[900px]:pl-3"
          >
            {description}
          </p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex-none max-w-full max-[899px]:w-full max-[899px]:overflow-x-auto">{actions}</div>
      ) : null}
    </div>
  );
}
