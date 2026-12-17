"use client";

import { Suspense, type ReactNode } from "react";
import { AppFooter } from "./app-footer";
import { AppHeader } from "./app-header";
import { AppSidebar } from "./app-sidebar";
import { CommandPalette } from "./command-palette";
import { RouteProgress } from "./route-progress";

interface AppShellProps {
  children: ReactNode;
}

/**
 * Layout del sistema autenticado: sidebar por secciones, header, contenido y footer.
 * En pantallas >=768px de ancho y >=560px de alto la página no hace scroll y solo el <main>
 * desplaza; en pantallas menores el flujo es normal.
 */
export function AppShell({ children }: AppShellProps) {
  return (
    <div className="flex min-h-dvh bg-background [@media(min-width:768px)_and_(min-height:560px)]:h-dvh [@media(min-width:768px)_and_(min-height:560px)]:overflow-hidden">
      <Suspense fallback={null}>
        <RouteProgress />
      </Suspense>
      <AppSidebar />
      <div className="flex min-w-0 flex-1 flex-col transition-[padding] duration-[240ms] ease-[cubic-bezier(.2,.8,.2,1)] lg:pl-[94px] lg:[html[data-sidebar=expanded]_&]:pl-[290px] motion-reduce:transition-none">
        <div className="flex w-full min-h-0 flex-1 flex-col gap-3.5 px-3 pt-3 lg:pr-3 lg:pl-1.5">
          <AppHeader />
          <main className="app-main flex min-h-0 flex-1 flex-col overflow-y-auto scroll-thin">{children}</main>
          <AppFooter />
        </div>
      </div>
      <CommandPalette />
    </div>
  );
}
