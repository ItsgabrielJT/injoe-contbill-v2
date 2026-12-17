"use client";

import { Suspense, useEffect, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";

/** Evento global para iniciar la barra de progreso. Acepta `detail.href` opcional. */
export const NAVIGATE_START_EVENT = "app:navigate-start";

/** Tiempo máximo antes de completar la barra si la navegación no cambia la ruta. */
const SAFETY_TIMEOUT_MS = 10000;
const FINISH_MS = 450;

type Stage = "idle" | "running" | "finishing";

function isSameLocation(href: URL): boolean {
  return href.pathname + href.search === window.location.pathname + window.location.search;
}

function RouteProgressTracker() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const routeKey = `${pathname}?${searchParams.toString()}`;

  const [stage, setStage] = useState<Stage>("idle");
  const [runId, setRunId] = useState(0);
  const [trackedRoute, setTrackedRoute] = useState(routeKey);

  // Al cambiar la ruta y había una navegación en curso, completa la barra.
  if (trackedRoute !== routeKey) {
    setTrackedRoute(routeKey);
    if (stage === "running") setStage("finishing");
  }

  // Escucha clics en enlaces internos y el evento global de navegación programática.
  useEffect(() => {
    function start() {
      setRunId((id) => id + 1);
      setStage("running");
    }

    function onClick(event: MouseEvent) {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const target = event.target;
      if (!(target instanceof Element)) return;
      const anchor = target.closest("a[href]");
      if (!(anchor instanceof HTMLAnchorElement)) return;
      if (anchor.hasAttribute("download")) return;
      if (anchor.target && anchor.target !== "_self") return;

      const url = new URL(anchor.href, window.location.href);
      if (url.origin !== window.location.origin || isSameLocation(url)) return;
      start();
    }

    function onNavigateStart(event: Event) {
      const detail = (event as CustomEvent<{ href?: string } | undefined>).detail;
      if (detail?.href) {
        const url = new URL(detail.href, window.location.href);
        if (isSameLocation(url)) return;
      }
      start();
    }

    document.addEventListener("click", onClick, true);
    window.addEventListener(NAVIGATE_START_EVENT, onNavigateStart);
    return () => {
      document.removeEventListener("click", onClick, true);
      window.removeEventListener(NAVIGATE_START_EVENT, onNavigateStart);
    };
  }, []);

  // Fin de la animación de cierre: la barra desaparece.
  useEffect(() => {
    if (stage !== "finishing") return;
    const timer = setTimeout(() => setStage("idle"), FINISH_MS);
    return () => clearTimeout(timer);
  }, [stage]);

  // Seguro: si la ruta no cambia, la barra se completa igualmente.
  useEffect(() => {
    if (stage !== "running") return;
    const timer = setTimeout(() => setStage("finishing"), SAFETY_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, [stage, runId]);

  if (stage === "idle") return null;

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed top-0 left-0 z-[100] h-[3px] rounded-r-full bg-primary"
      style={{
        animation:
          stage === "running"
            ? "app-route-progress 1.5s cubic-bezier(.2,.8,.2,1) forwards"
            : `app-route-finish ${FINISH_MS}ms ease-out forwards`,
      }}
      key={`${runId}-${stage}`}
    />
  );
}

/** Barra superior de progreso al navegar entre rutas internas. */
export function RouteProgress() {
  return (
    <Suspense fallback={null}>
      <RouteProgressTracker />
    </Suspense>
  );
}
