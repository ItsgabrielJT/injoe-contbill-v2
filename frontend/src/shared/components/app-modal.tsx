"use client";

import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";
import { cn } from "@/shared/lib/utils";

export type AppModalSize = "sm" | "md" | "lg" | "xl" | "full";

const SIZE_CLASSES: Record<AppModalSize, string> = {
  sm: "sm:max-w-md",
  md: "sm:max-w-2xl",
  lg: "sm:max-w-4xl",
  xl: "sm:max-w-6xl",
  full: "sm:max-w-[96vw]",
};

export interface AppModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  size?: AppModalSize;
  children: ReactNode;
  /** Contenido fijo al pie del modal (botones de acción). */
  footer?: ReactNode;
  icon?: LucideIcon;
}

/**
 * Modal estándar en columna flex con altura máxima (92vh): encabezado y pie fijos,
 * y solo el cuerpo hace scroll. Nada del cuerpo se pinta fuera de su área.
 */
export function AppModal({
  open,
  onOpenChange,
  title,
  description,
  size = "md",
  children,
  footer,
  icon: Icon,
}: AppModalProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className={cn(
          "flex max-h-[92vh] w-[calc(100%-1rem)] max-w-[calc(100%-1rem)] flex-col gap-0 overflow-hidden p-0 max-sm:h-dvh max-sm:max-h-dvh max-sm:w-full max-sm:max-w-full max-sm:rounded-none sm:w-full",
          SIZE_CLASSES[size],
        )}
      >
        <DialogHeader className="shrink-0 flex-row items-start gap-3 border-b border-border px-6 py-4 pr-12 text-left">
          {Icon ? (
            <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-info-soft text-info">
              <Icon className="size-4" aria-hidden="true" />
            </span>
          ) : null}
          <div className="flex min-w-0 flex-col gap-1">
            <DialogTitle className="text-base font-semibold">{title}</DialogTitle>
            {description ? <DialogDescription>{description}</DialogDescription> : null}
          </div>
        </DialogHeader>
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-4">{children}</div>
        {footer ? (
          <DialogFooter className="m-0 shrink-0 gap-2 rounded-none border-t border-border bg-muted/60 px-6 py-3 sm:justify-end">
            <div className="flex w-full items-center gap-2">{footer}</div>
          </DialogFooter>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
