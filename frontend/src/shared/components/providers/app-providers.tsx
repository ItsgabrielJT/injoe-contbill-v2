"use client";

import type { ReactNode } from "react";
import { Toaster } from "@/shared/components/ui/sonner";
import { TooltipProvider } from "@/shared/components/ui/tooltip";
import { QueryProvider } from "./query-provider";

/** Proveedores globales de la app: TanStack Query, tooltips y notificaciones (sonner). */
export function AppProviders({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <QueryProvider>
      <TooltipProvider>
        {children}
        <Toaster position="top-right" richColors closeButton />
      </TooltipProvider>
    </QueryProvider>
  );
}
