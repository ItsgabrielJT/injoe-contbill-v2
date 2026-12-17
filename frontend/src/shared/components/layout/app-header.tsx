"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight, House, Menu, Search } from "lucide-react";
import { SwitcherPunto } from "@/modules/acceso/presentation/components/switcher-punto";
import { UserMenu } from "@/modules/acceso/presentation/components/user-menu";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { cn } from "@/shared/lib/utils";
import { OPEN_SIDEBAR_EVENT } from "./app-sidebar";
import { findNavItem } from "./navegacion";

const CONTROL_CLASS =
  "inline-flex h-10 items-center rounded-xl transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none";

function isMacPlatform(): boolean {
  if (typeof navigator === "undefined") return false;
  return /mac|iphone|ipad|ipod/i.test(navigator.platform ?? "");
}

function openSidebar() {
  window.dispatchEvent(new Event(OPEN_SIDEBAR_EVENT));
}

function openPalette() {
  window.dispatchEvent(new Event("app:open-palette"));
}

/** Barra superior: menú móvil, ruta, buscador de módulos, punto de emisión y usuario. */
export function AppHeader() {
  const { sesion } = useSesionContext();
  const pathname = usePathname();

  if (!sesion) {
    return null;
  }

  const current = findNavItem(pathname);
  const mac = isMacPlatform();

  return (
    <header className="flex h-[60px] flex-none items-center justify-between gap-3 rounded-[18px] border border-border bg-card px-2.5 pl-4 shadow-[0_1px_2px_rgba(20,20,20,.04),0_8px_24px_rgba(20,20,20,.05)] max-sm:h-14 max-sm:px-2 max-sm:pl-2">
      <div className="flex min-w-0 flex-1 items-center gap-3 overflow-hidden">
        <button
          type="button"
          aria-label="Abrir menú"
          onClick={openSidebar}
          className={cn(
            CONTROL_CLASS,
            "w-10 flex-none justify-center border border-border bg-card text-muted-foreground hover:border-primary hover:text-foreground lg:hidden",
          )}
        >
          <Menu className="size-5" />
        </button>

        <nav aria-label="Ruta" className="flex min-w-0 items-center gap-1.5 text-sm whitespace-nowrap uppercase max-md:hidden">
          <Link
            href="/dashboard"
            aria-label="Inicio"
            title="Inicio"
            className="inline-grid size-7 flex-none place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-card-2 hover:text-foreground"
          >
            <House className="size-4" />
          </Link>
          {current ? (
            <>
              <ChevronRight className="size-3.5 flex-none text-muted-foreground" aria-hidden="true" />
              <span className="flex-none text-muted-foreground">{current.section}</span>
              <ChevronRight className="size-3.5 flex-none text-muted-foreground" aria-hidden="true" />
              <span aria-current="page" className="min-w-0 truncate font-semibold text-foreground">
                {current.label}
              </span>
            </>
          ) : null}
        </nav>
      </div>

      <div className="flex flex-none items-center gap-2.5">
        <button
          type="button"
          aria-label="Buscar módulo"
          onClick={openPalette}
          className={cn(
            CONTROL_CLASS,
            "gap-2.5 border border-border bg-card pr-3 pl-3.5 text-sm text-muted-foreground uppercase hover:border-primary hover:text-foreground max-sm:w-10 max-sm:justify-center max-sm:px-0",
          )}
        >
          <Search className="size-4 flex-none" />
          <span className="max-sm:hidden">Buscar módulo</span>
          <kbd className="rounded-md border border-border bg-card-2 px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground max-sm:hidden">
            {mac ? "⌘K" : "CTRL K"}
          </kbd>
        </button>

        <SwitcherPunto />

        <UserMenu />
      </div>
    </header>
  );
}
