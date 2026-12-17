import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { usePermissions } from "@/shared/permissions";
import { cn } from "@/shared/lib/utils";

export interface SectionCardProps {
  /** Se muestra en mayúsculas (CSS). */
  title: string;
  icon?: LucideIcon;
  required?: boolean;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Versión compacta para formularios y lecturas densas: padding 4, gap 3 y título menor. */
  dense?: boolean;
  /** Permiso requerido para mostrar la tarjeta. Si el usuario no lo tiene, no se renderiza. Sin valor, no exige permiso. */
  permission?: string | string[];
}

/** Tarjeta de sección: título en mayúsculas con icono a la izquierda. */
export function SectionCard({
  title,
  icon: Icon,
  required,
  actions,
  children,
  className,
  dense = false,
  permission,
}: SectionCardProps) {
  const { canAny } = usePermissions();
  if (permission !== undefined && !canAny(Array.isArray(permission) ? permission : [permission])) {
    return null;
  }

  return (
    <section className={cn("rounded-2xl border border-border bg-card p-5", dense && "flex flex-col gap-3 p-4", className)}>
      <header className={cn("flex items-center justify-between gap-3", dense ? "" : "mb-4")}>
        <h3
          className={cn(
            "flex items-center gap-2 font-semibold tracking-wider text-muted-foreground uppercase",
            dense ? "text-[11px]" : "text-xs",
          )}
        >
          {Icon ? <Icon className={cn(dense ? "size-3.5" : "size-4")} aria-hidden="true" /> : null}
          {title}
          {required ? <span className="text-destructive">*</span> : null}
        </h3>
        {actions}
      </header>
      {children}
    </section>
  );
}
