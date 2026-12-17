"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { cn } from "@/shared/lib/utils";

/** Orden de las pantallas de acceso: define la dirección del deslizado. */
const ROUTE_ORDER: Record<string, number> = {
  "/login": 0,
  "/seleccionar-punto": 1,
};

interface AuthSlideProps {
  children: ReactNode;
}

/**
 * Contenido de las pantallas de acceso. Al cambiar de ruta, el contenido nuevo entra deslizándose
 * según el sentido de la navegación (adelante: desde la derecha).
 */
export function AuthSlide({ children }: AuthSlideProps) {
  const pathname = usePathname();
  const index = ROUTE_ORDER[pathname] ?? 0;
  const previousIndexRef = useRef(index);
  const direction = index >= previousIndexRef.current ? 1 : -1;

  useEffect(() => {
    previousIndexRef.current = index;
  }, [index]);

  return (
    <div className="overflow-clip">
      <SlideEnter key={pathname} direction={direction}>
        {children}
      </SlideEnter>
    </div>
  );
}

/** Se remonta por ruta; la dirección se fija al montar para que la animación no se reinicie. */
function SlideEnter({ direction, children }: { direction: number; children: ReactNode }) {
  const [enterFrom] = useState(direction);

  return (
    <div
      className={cn(
        "animate-in fade-in ease-[cubic-bezier(0.2,0.8,0.2,1)] motion-reduce:animate-none",
        enterFrom > 0 ? "slide-in-from-right-8" : "slide-in-from-left-8",
      )}
    >
      {children}
    </div>
  );
}
