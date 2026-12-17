"use client";

import { useRouter } from "next/navigation";
import { ChevronDown, LogOut } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/shared/components/ui/dropdown-menu";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { getInitials } from "../format";

/** Menú del usuario: identidad, roles (solo informativos) y cerrar sesión. */
export function UserMenu() {
  const { sesion, cerrar } = useSesionContext();
  const router = useRouter();

  if (!sesion) {
    return null;
  }

  const { usuario } = sesion;

  function handleLogout() {
    cerrar();
    router.replace("/login");
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="inline-flex items-center gap-2 rounded-xl py-1 pr-2 pl-1 transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50">
        <span aria-hidden="true" className="flex size-8 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
          {getInitials(usuario.nombreCompleto)}
        </span>
        <span className="hidden text-sm font-medium text-foreground uppercase sm:inline">{usuario.nombreCompleto}</span>
        <ChevronDown className="size-4 text-muted-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex flex-col gap-0.5">
            <span className="text-sm font-medium text-foreground">{usuario.nombreCompleto}</span>
            <span className="text-xs text-muted-foreground">{usuario.correo}</span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <div className="px-1.5 py-2">
          <p className="mb-1.5 text-xs font-medium text-muted-foreground uppercase">ROLES</p>
          {usuario.roles.length > 0 ? (
            <div className="flex flex-wrap gap-1.5">
              {usuario.roles.map((rol) => (
                <span key={rol} className="rounded-md bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary uppercase">
                  {rol}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground uppercase">SIN ROLES ASIGNADOS</p>
          )}
        </div>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={handleLogout}>
          <LogOut className="size-4" />
          CERRAR SESIÓN
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
