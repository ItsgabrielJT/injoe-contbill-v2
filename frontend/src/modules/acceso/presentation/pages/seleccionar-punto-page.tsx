"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { SelectorPuntoEmision } from "@/modules/acceso/presentation/components/selector-punto-emision";
import { AuthSlide } from "@/modules/acceso/presentation/components/auth-slide";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { getInitials } from "@/modules/acceso/presentation/format";

export function SeleccionarPuntoPage() {
  const router = useRouter();
  const { sesion, listo, seleccionarPunto, cargando, cerrar } = useSesionContext();

  useEffect(() => {
    if (!listo) {
      return;
    }
    if (!sesion) {
      router.replace("/login");
      return;
    }
    const puntos = sesion.empresas.flatMap((empresa) => empresa.puntosEmision);
    if (puntos.length === 1 && sesion.requiereSeleccion) {
      void seleccionarPunto(puntos[0].id);
    }
  }, [listo, router, seleccionarPunto, sesion]);

  if (!sesion) {
    return null;
  }

  function handleLogout() {
    cerrar();
    router.replace("/login");
  }

  return (
    <div className="relative min-h-dvh">
      <div className="fixed top-4 right-4 z-40 flex items-center gap-2.5 rounded-full border border-white/30 bg-card py-1 pr-2 pl-1 shadow-soft">
        <span aria-hidden="true" className="flex size-8 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
          {getInitials(sesion.usuario.nombreCompleto)}
        </span>
        <span className="hidden text-[13px] font-medium whitespace-nowrap text-foreground uppercase min-[560px]:inline">
          {sesion.usuario.nombreCompleto}
        </span>
        <button
          type="button"
          onClick={handleLogout}
          aria-label="Cerrar sesión"
          className="inline-flex h-9 items-center gap-2 rounded-full px-3 text-[13px] font-medium whitespace-nowrap text-foreground uppercase transition-colors hover:bg-card-2 focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          <LogOut className="size-4 shrink-0" aria-hidden="true" />
          <span className="max-[559px]:hidden">CERRAR SESIÓN</span>
        </button>
      </div>
      <AuthSlide>
        <SelectorPuntoEmision empresas={sesion.empresas} cargando={cargando} onSelect={(punto) => void seleccionarPunto(punto.id)} />
      </AuthSlide>
    </div>
  );
}
