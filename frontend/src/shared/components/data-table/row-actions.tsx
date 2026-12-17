"use client";

import { Loader2Icon, type LucideIcon } from "lucide-react";
import { AppButton } from "@/shared/components/app-button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/shared/components/ui/tooltip";
import { usePermissions } from "@/shared/permissions";
import { cn } from "@/shared/lib/utils";

export interface RowAction {
  /** Texto accesible y de tooltip. */
  label: string;
  icon: LucideIcon;
  onClick: () => void;
  /** danger para acciones destructivas (texto rojo). */
  tone?: "default" | "danger";
  hidden?: boolean;
  /** Permiso requerido para mostrar la acción. Sin valor, la acción no exige permiso. */
  permission?: string | string[];
  /** Deshabilita el botón (p. ej. mientras hay una mutación pendiente sobre esa fila). */
  disabled?: boolean;
  /** Muestra un spinner en lugar del icono mientras la acción está en curso. */
  loading?: boolean;
}

export interface RowActionsProps {
  actions: RowAction[];
}

/** Botones de icono de una fila de tabla, con tooltip y etiqueta accesible. */
export function RowActions({ actions }: Readonly<RowActionsProps>) {
  const { canAny } = usePermissions();
  const visible = actions.filter(
    (action) =>
      !action.hidden &&
      (action.permission === undefined || canAny(Array.isArray(action.permission) ? action.permission : [action.permission])),
  );

  return (
    <div className="flex items-center justify-end gap-1">
      {visible.map((action) => {
        const Icon = action.icon;
        return (
          <Tooltip key={action.label}>
            <TooltipTrigger
              render={
                <AppButton
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={action.disabled || action.loading}
                  aria-busy={action.loading || undefined}
                  aria-label={action.label}
                  className={cn(
                    "size-8 px-0",
                    action.tone === "danger" && "text-destructive hover:bg-destructive/10 hover:text-destructive",
                  )}
                  onClick={(event) => {
                    event.stopPropagation();
                    action.onClick();
                  }}
                />
              }
            >
              {action.loading ? <Loader2Icon className="animate-spin" aria-hidden="true" /> : <Icon aria-hidden="true" />}
            </TooltipTrigger>
            <TooltipContent>{action.label}</TooltipContent>
          </Tooltip>
        );
      })}
    </div>
  );
}
