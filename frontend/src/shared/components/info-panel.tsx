import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/shared/lib/utils";

export type InfoPanelTone = "info" | "warning" | "success";

const TONE_STYLES: Record<InfoPanelTone, { container: string; title: string }> = {
  info: { container: "border-info-border bg-info-soft", title: "text-info" },
  warning: { container: "border-warning/30 bg-warning-soft", title: "text-warning" },
  success: { container: "border-success-border bg-success-soft", title: "text-success" },
};

export interface InfoPanelProps {
  title: string;
  icon?: LucideIcon;
  tone?: InfoPanelTone;
  children: ReactNode;
}

/** Panel informativo de color suave (azul por defecto) con título e icono. */
export function InfoPanel({ title, icon: Icon, tone = "info", children }: InfoPanelProps) {
  const styles = TONE_STYLES[tone];

  return (
    <div role="note" className={cn("flex flex-col gap-3 rounded-2xl border p-4", styles.container)}>
      <div className={cn("flex items-center gap-2 text-sm font-semibold", styles.title)}>
        {Icon ? <Icon className="size-4" aria-hidden="true" /> : null}
        {title}
      </div>
      <div className="text-sm text-foreground uppercase">{children}</div>
    </div>
  );
}
