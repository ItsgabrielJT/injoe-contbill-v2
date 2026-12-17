import type { ReactNode } from "react";
import { AUTH_BACKGROUND_SRC, LOGO_LOGIN, NOMBRE_SISTEMA } from "@/shared/lib/brand";
import { cn } from "@/shared/lib/utils";
import styles from "./auth-shell.module.css";

interface AuthVisualPanelProps {
  /** Contenido inferior del panel (titular, tarjetas, marquee, etc.). */
  children?: ReactNode;
  className?: string;
}

/**
 * Panel visual con la foto de fondo, gradiente oscuro abajo y recorte de esquina
 * superior izquierda con el logo. Solo se muestra desde 900px.
 */
export function AuthVisualPanel({ children, className }: AuthVisualPanelProps) {
  return (
    <aside
      aria-label={`Presentación de ${NOMBRE_SISTEMA}`}
      className={cn(
        "relative isolate hidden min-h-0 min-w-0 flex-col justify-end overflow-hidden rounded-[26px] rounded-tl-none p-10 text-white min-[900px]:flex",
        className,
      )}
    >
      <div
        aria-hidden="true"
        className="absolute inset-0 -z-10 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${AUTH_BACKGROUND_SRC})` }}
      />
      <div aria-hidden="true" className={cn("absolute inset-0 -z-10", styles.visualShade)} />

      <div className={styles.notch}>
        {/* eslint-disable-next-line @next/next/no-img-element -- logo local de marca */}
        <img src={LOGO_LOGIN} alt={NOMBRE_SISTEMA} className="block h-auto w-[170px] max-w-full object-contain" />
      </div>

      <div className="relative z-10 flex min-h-0 flex-1 flex-col justify-end gap-8">{children}</div>
    </aside>
  );
}
