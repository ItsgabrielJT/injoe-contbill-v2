"use client";

import type { ReactNode } from "react";
import { BookOpen, ChartColumn, CreditCard, FileText, Package, Percent, RotateCcw } from "lucide-react";
import { LOGO_SISTEMA, NOMBRE_SISTEMA } from "@/shared/lib/brand";
import { cn } from "@/shared/lib/utils";
import { AuthVisualPanel } from "./auth-visual-panel";
import styles from "./auth-shell.module.css";

/** Módulos que se muestran en el marquee del panel de acceso. */
const MODULES = [
  { label: "Facturación SRI", icon: FileText },
  { label: "Contabilidad", icon: BookOpen },
  { label: "Cobros", icon: CreditCard },
  { label: "Inventario", icon: Package },
  { label: "Notas de crédito", icon: RotateCcw },
  { label: "Retenciones", icon: Percent },
  { label: "Reportes", icon: ChartColumn },
] as const;

interface AuthShellProps {
  children: ReactNode;
  /**
   * "auth": formulario a la izquierda (44/56) y panel de marca a la derecha.
   * "pick": contenido a la izquierda (56/44) y panel a la derecha (selección de punto).
   */
  variant?: "auth" | "pick";
  /** Contenido del panel derecho. Por defecto, el titular y el marquee de módulos. */
  panel?: ReactNode;
}

/**
 * Shell visual de las pantallas de acceso: fondo degradado azul, card blanca y panel visual.
 * En móviles (<900px) el panel se oculta.
 */
export function AuthShell({ children, variant = "auth", panel }: AuthShellProps) {
  const isAuth = variant === "auth";

  return (
    <div className="relative isolate flex min-h-dvh items-center justify-center p-4 sm:p-6">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10 bg-gradient-to-br from-primary-dark via-primary to-primary-soft/30"
      />
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 bg-[rgba(8,20,34,0.35)]" />

      <div
        className={cn(
          "relative z-0 grid w-[min(1200px,100%)] gap-0 rounded-[36px] bg-card shadow-[0_30px_80px_rgba(8,20,34,0.25)]",
          isAuth ? "min-h-[min(760px,calc(100dvh-48px))] p-2 min-[900px]:gap-4 min-[900px]:p-4" : "h-auto p-2 min-[900px]:h-[min(760px,calc(100dvh-48px))] min-[900px]:gap-4 min-[900px]:p-4",
          isAuth ? "min-[900px]:grid-cols-[minmax(0,44fr)_minmax(0,56fr)]" : "min-[900px]:grid-cols-[minmax(0,56fr)_minmax(0,44fr)]",
        )}
      >
        <section
          className={cn(
            "flex min-w-0 flex-col justify-center",
            isAuth ? "px-[22px] py-8 min-[900px]:px-14 min-[900px]:py-12" : "min-h-0 px-[18px] py-6 min-[900px]:px-12 min-[900px]:py-10",
          )}
        >
          {isAuth ? (
            <div className="w-full max-w-[400px]">
              {/* eslint-disable-next-line @next/next/no-img-element -- logo local de marca */}
              <img src={LOGO_SISTEMA} alt={NOMBRE_SISTEMA} className="mb-7 block h-9 w-auto min-[900px]:hidden" />
              {children}
            </div>
          ) : (
            children
          )}
        </section>

        {panel ?? (
          <AuthVisualPanel>
            <div className="mx-auto w-full max-w-[520px] text-center">
              <p
                className="mb-[18px] font-heading text-[clamp(30px,3.2vw,46px)] leading-[1.08] font-bold tracking-[-0.02em] uppercase"
                style={{ textShadow: "0 2px 20px rgba(0,0,0,0.35)" }}
              >
                CONTABILIDAD Y FACTURACIÓN ELECTRÓNICA, EN ORDEN.
              </p>
              <p className="mx-auto max-w-[440px] text-base leading-[1.55] text-white/70 uppercase">
                UN SOLO LUGAR PARA TUS EMPRESAS, PUNTOS DE EMISIÓN Y COMPROBANTES ELECTRÓNICOS SRI.
              </p>
            </div>

            <div>
              <p className="mb-4 text-center text-[13px] font-semibold tracking-[0.04em] text-primary-soft uppercase">
                TODO EN UN SISTEMA
              </p>
              <div className={styles.marqueeMask}>
                <div className={cn("flex w-max", styles.marqueeTrack)}>
                  <MarqueeGroup />
                  <MarqueeGroup ariaHidden />
                </div>
              </div>
            </div>
          </AuthVisualPanel>
        )}
      </div>
    </div>
  );
}

function MarqueeGroup({ ariaHidden = false }: { ariaHidden?: boolean }) {
  return (
    <div className="flex shrink-0 gap-12 pr-12" aria-hidden={ariaHidden || undefined}>
      {MODULES.map(({ label, icon: Icon }) => (
        <span
          key={label}
          className="inline-flex items-center gap-3 font-heading text-xl font-semibold whitespace-nowrap text-white/85 uppercase"
        >
          <Icon className="size-[22px] shrink-0" aria-hidden="true" />
          {label}
        </span>
      ))}
    </div>
  );
}
