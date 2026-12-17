import type { ReactNode } from "react";
import { LOGO_SISTEMA, NOMBRE_SISTEMA } from "@/shared/lib/brand";
import { cn } from "@/shared/lib/utils";
import styles from "./auth-shell.module.css";

const VIDEO_SRC = "https://videos.pexels.com/video-files/3066460/3066460-uhd_2732_1440_24fps.mp4";

interface AuthVisualPanelProps {
  /** Contenido inferior del panel (titular, tarjetas, marquee, etc.). */
  children?: ReactNode;
  className?: string;
}

/**
 * Panel visual con video de fondo, gradiente oscuro abajo y recorte de esquina superior izquierda
 * con el logo. Solo se muestra desde 900px.
 */
export function AuthVisualPanel({ children, className }: AuthVisualPanelProps) {
  return (
    <aside
      aria-label={`Presentación de ${NOMBRE_SISTEMA}`}
      className={cn(
        "relative isolate hidden min-h-0 min-w-0 flex-col justify-end overflow-hidden rounded-[26px] rounded-tl-none bg-primary-dark p-10 text-white min-[900px]:flex",
        className,
      )}
    >
      <video
        aria-hidden="true"
        autoPlay
        loop
        muted
        playsInline
        className="absolute inset-0 -z-10 size-full object-cover"
      >
        <source src={VIDEO_SRC} type="video/mp4" />
      </video>
      <div aria-hidden="true" className={cn("absolute inset-0 -z-10", styles.visualShade)} />

      <div className={styles.notch}>
        {/* eslint-disable-next-line @next/next/no-img-element -- logo local de marca */}
        <img src={LOGO_SISTEMA} alt={NOMBRE_SISTEMA} className="block h-10 w-auto" />
      </div>

      <div className="relative z-10 flex min-h-0 flex-1 flex-col justify-end gap-8">{children}</div>
    </aside>
  );
}
