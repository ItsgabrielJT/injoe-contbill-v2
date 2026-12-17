"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore, type CSSProperties } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronDown, Pin, PinOff, Search, type LucideIcon } from "lucide-react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { LOGO_SISTEMA, NOMBRE_SISTEMA } from "@/shared/lib/brand";
import { LOGO_EMPRESA_ACTUALIZADO_EVENT, cargarLogoEmpresa } from "@/shared/lib/logo-empresa";
import { cn } from "@/shared/lib/utils";
import { findNavItem, navSections, normalizeSearch, type NavItem, type NavSection } from "./navegacion";

/** Evento global que dispara el botón de menú del header para abrir el menú en móvil. */
export const OPEN_SIDEBAR_EVENT = "app:open-sidebar";

const DESKTOP_QUERY = "(min-width: 1024px)";
const COLLAPSE_DELAY_MS = 120;
const COLLAPSED_WIDTH_PX = 76;
const EXPANDED_WIDTH_PX = 272;
const PIN_STORAGE_KEY = "contbill.sidebar.pinned";

/** Medidas responsivas del rail. */
const RAIL_VARS = {
  "--rb": "clamp(32px,5.2vh,44px)",
  "--rg": "clamp(4px,.9vh,10px)",
  "--ri": "clamp(24px,4.1vh,34px)",
} as CSSProperties;

const FOCUS_RING = "outline-none focus-visible:outline-2 focus-visible:outline-white focus-visible:-outline-offset-2";

/** Fade + slide de etiquetas: aparecen con retraso al expandir y se ocultan al colapsar. */
function fade(expanded: boolean): string {
  return cn(
    "transition-[opacity,transform] duration-[180ms] motion-reduce:transition-none",
    expanded ? "translate-x-0 opacity-100 delay-[60ms]" : "-translate-x-1.5 opacity-0 delay-0",
  );
}

function subscribeDesktop(onChange: () => void): () => void {
  const mq = window.matchMedia(DESKTOP_QUERY);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

function getIsDesktop(): boolean {
  return window.matchMedia(DESKTOP_QUERY).matches;
}

function useIsDesktop(): boolean {
  return useSyncExternalStore(subscribeDesktop, getIsDesktop, () => true);
}

interface NavRowProps {
  item: NavItem;
  active: boolean;
  expanded: boolean;
  showSection: boolean;
}

function NavRow({ item, active, expanded, showSection }: NavRowProps) {
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      title={item.label}
      className={cn(
        "relative flex h-[var(--ri)] w-full flex-none items-center gap-2.5 rounded-[10px] pr-2 pl-2.5 whitespace-nowrap text-[13px] font-medium transition-colors duration-150 motion-reduce:transition-none",
        FOCUS_RING,
        active ? "bg-white/10 text-card" : "text-rail-text hover:bg-white/[0.06] hover:text-card",
      )}
    >
      {active && <span aria-hidden="true" className="absolute top-2 bottom-2 left-0 w-[3px] rounded-[2px] bg-primary" />}
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      <span className={cn("min-w-0 flex-1 truncate", fade(expanded))}>{item.label}</span>
      {showSection && (
        <span className="max-w-[45%] shrink-0 truncate text-[11px] text-rail-text opacity-60">{item.section}</span>
      )}
    </Link>
  );
}

interface NavSectionGroupProps {
  title: NavSection;
  icon: LucideIcon;
  items: readonly NavItem[];
  open: boolean;
  active: boolean;
  activeHref: string | undefined;
  expanded: boolean;
  onToggle: () => void;
}

function NavSectionGroup({ title, icon: SectionIcon, items, open, active, activeHref, expanded, onToggle }: NavSectionGroupProps) {
  const contentId = useId();

  return (
    <div className="mb-[calc(var(--rg)*0.35)]">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-controls={contentId}
        title={title}
        aria-label={title}
        className={cn(
          "flex h-[var(--rb)] w-full items-center rounded-[14px] text-left text-rail-text transition-colors duration-150 hover:text-card motion-reduce:transition-none",
          FOCUS_RING,
          !expanded && "justify-center",
        )}
      >
        <span
          className={cn(
            "grid size-[var(--rb)] shrink-0 place-items-center rounded-[14px] transition-colors duration-150 motion-reduce:transition-none",
            active ? "bg-card text-rail" : "bg-rail-btn text-rail-text",
          )}
        >
          <SectionIcon aria-hidden="true" className="size-[18px]" />
        </span>
        <span className={cn("flex min-w-0 items-center overflow-hidden", expanded ? "flex-1 gap-2 pl-2.5" : "w-0 flex-none")}>
          <span className={cn("min-w-0 flex-1 truncate text-left text-sm font-semibold", fade(expanded))}>
            {title}
          </span>
          <span className={cn("flex-none", fade(expanded))}>
            <ChevronDown
              aria-hidden="true"
              className={cn(
                "size-4 transition-transform duration-[220ms] ease-[cubic-bezier(.2,.8,.2,1)] motion-reduce:transition-none",
                open && "rotate-180",
              )}
            />
          </span>
        </span>
      </button>

      <div
        id={contentId}
        inert={!open}
        className={cn(
          "grid transition-[grid-template-rows] duration-[220ms] ease-[cubic-bezier(.2,.8,.2,1)] motion-reduce:transition-none",
          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]",
        )}
      >
        <div className="min-h-0 overflow-hidden">
          <div className={cn("flex flex-col gap-px pl-[var(--rb)]", open && "pb-0.5")}>
            {items.map((item) => (
              <NavRow key={item.href} item={item} active={activeHref === item.href} expanded={expanded} showSection={false} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/** Sidebar del sistema: rail colapsable en escritorio y menú off-canvas en móvil. */
export function AppSidebar() {
  const { sesion, empresaActiva } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const empresaId = empresaActiva?.id;
  const pathname = usePathname();
  const isDesktop = useIsDesktop();
  const sections = navSections();
  const items = sections.flatMap((section) => section.items);

  const [hovered, setHovered] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [query, setQuery] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [logoSrc, setLogoSrc] = useState(LOGO_SISTEMA);
  const [trackedPath, setTrackedPath] = useState(pathname);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const activeItem = findNavItem(pathname);
  const activeHref = activeItem?.href;
  const activeSection = activeItem?.section ?? null;
  const [openSection, setOpenSection] = useState<NavSection | null>(activeSection);
  const [trackedSection, setTrackedSection] = useState<NavSection | null>(activeSection);

  // Al cambiar de ruta: cierra el menú móvil y abre la sección de la ruta activa.
  if (trackedPath !== pathname) {
    setTrackedPath(pathname);
    setMobileOpen(false);
  }
  if (trackedSection !== activeSection) {
    setTrackedSection(activeSection);
    setOpenSection(activeSection);
  }

  // Apertura desde el botón de menú del header (solo móvil).
  useEffect(() => {
    function onOpen() {
      if (window.matchMedia(DESKTOP_QUERY).matches) return;
      setMobileOpen(true);
    }
    window.addEventListener(OPEN_SIDEBAR_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_SIDEBAR_EVENT, onOpen);
  }, []);

  const mobileActive = !isDesktop && mobileOpen;

  // Esc cierra el menú móvil y se bloquea el scroll del body mientras está abierto.
  useEffect(() => {
    if (!mobileActive) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileOpen(false);
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileActive]);

  // Preferencia de fijado persistida en localStorage (solo se lee tras montar).
  useEffect(() => {
    try {
      setPinned(window.localStorage.getItem(PIN_STORAGE_KEY) === "1");
    } catch {
      // Almacenamiento no disponible: el menú arranca sin fijar.
    }
  }, []);

  useEffect(() => {
    const timerRef = closeTimer;
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, []);

  // Estado expandido real del rail en escritorio: el layout lo lee para empujar el contenido.
  const railExpanded = isDesktop && (hovered || pinned);

  useEffect(() => {
    document.documentElement.dataset.sidebar = railExpanded ? "expanded" : "collapsed";
  }, [railExpanded]);

  useEffect(() => {
    return () => {
      delete document.documentElement.dataset.sidebar;
    };
  }, []);

  // Logo de la empresa activa; se recarga al cambiar de empresa o al subir/borrar el logo.
  useEffect(() => {
    if (!token) return;
    let activo = true;
    async function cargar() {
      const src = await cargarLogoEmpresa(token);
      if (activo) setLogoSrc(src);
    }
    void cargar();
    window.addEventListener(LOGO_EMPRESA_ACTUALIZADO_EVENT, cargar);
    return () => {
      activo = false;
      window.removeEventListener(LOGO_EMPRESA_ACTUALIZADO_EVENT, cargar);
    };
  }, [token, empresaId]);

  if (!sesion) {
    return null;
  }

  // En móvil el rail siempre usa el diseño expandido.
  const expanded = !isDesktop || hovered || pinned;
  const companyName = empresaActiva?.nombre ?? NOMBRE_SISTEMA;

  function togglePinned() {
    const next = !pinned;
    setPinned(next);
    try {
      window.localStorage.setItem(PIN_STORAGE_KEY, next ? "1" : "0");
    } catch {
      // Sin almacenamiento el fijado sigue activo solo en la sesión actual.
    }
  }

  function handleEnter() {
    if (!isDesktop) return;
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
    setHovered(true);
  }

  function handleLeave() {
    if (!isDesktop) return;
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
    if (pinned) {
      setHovered(false);
      return;
    }
    closeTimer.current = setTimeout(() => {
      closeTimer.current = null;
      setHovered(false);
      setQuery("");
    }, COLLAPSE_DELAY_MS);
  }

  const normalizedQuery = normalizeSearch(query.trim());
  const searching = normalizedQuery.length > 0;
  const searchHits = searching ? items.filter((item) => normalizeSearch(item.label).includes(normalizedQuery)) : [];

  return (
    <>
      {mobileActive && (
        <div aria-hidden="true" className="fixed inset-0 z-[45] bg-black/35" onClick={() => setMobileOpen(false)} />
      )}

      <aside
        aria-label="Navegación principal"
        inert={!isDesktop && !mobileOpen}
        onMouseEnter={handleEnter}
        onMouseLeave={handleLeave}
        style={{
          ...RAIL_VARS,
          width: isDesktop ? (railExpanded ? EXPANDED_WIDTH_PX : COLLAPSED_WIDTH_PX) : "min(300px, 86vw)",
          transform: isDesktop || mobileOpen ? "none" : "translateX(-110%)",
        }}
        className={cn(
          "fixed top-3 bottom-3 left-3 z-50 flex flex-col overflow-hidden rounded-[24px] bg-rail transition-[width,padding,box-shadow,transform] duration-[240ms] ease-[cubic-bezier(.2,.8,.2,1)] motion-reduce:transition-none",
          expanded ? "px-3 py-4" : "p-4",
        )}
      >
        <div className={cn("mb-[var(--rg)] flex flex-none items-center", expanded ? "gap-3" : "gap-0")}>
          <span
            aria-hidden="true"
            className="grid size-[var(--rb)] flex-none place-items-center overflow-hidden rounded-full bg-card"
          >
            {/* eslint-disable-next-line @next/next/no-img-element -- logo de empresa (dataURL) o de marca */}
            <img src={token ? logoSrc : LOGO_SISTEMA} alt="" className="size-full object-contain p-1" />
          </span>
          <span
            className={cn("min-w-0 flex-1 truncate text-sm font-semibold whitespace-nowrap text-card uppercase", fade(expanded))}
          >
            {companyName}
          </span>
          {isDesktop && expanded && (
            <button
              type="button"
              onClick={togglePinned}
              aria-pressed={pinned}
              aria-label={pinned ? "Soltar menú" : "Fijar menú"}
              title={pinned ? "Soltar menú" : "Fijar menú"}
              className={cn(
                "grid size-8 flex-none place-items-center rounded-[10px] transition-colors duration-150 motion-reduce:transition-none",
                FOCUS_RING,
                pinned ? "bg-white/10 text-primary" : "text-rail-text hover:bg-white/[0.06] hover:text-card",
              )}
            >
              {pinned ? <PinOff aria-hidden="true" className="size-4" /> : <Pin aria-hidden="true" className="size-4" />}
            </button>
          )}
        </div>

        {expanded && (
          <div className="relative mb-[var(--rg)] flex-none">
            <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-rail-text" />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Buscar"
              aria-label="Buscar módulo"
              autoComplete="off"
              className={cn(
                "h-[clamp(30px,4.8vh,40px)] w-full rounded-[12px] border-0 bg-rail-btn py-0 pr-3 pl-[38px] text-[13px] text-card uppercase placeholder:text-rail-text",
                "outline-none focus-visible:outline-2 focus-visible:outline-white",
              )}
            />
          </div>
        )}

        <nav
          aria-label="Módulos"
          className="-mx-1 min-h-0 flex-1 overflow-x-hidden overflow-y-auto px-1 [scrollbar-color:hsl(var(--rail-btn))_transparent] [scrollbar-width:thin]"
        >
          {searching ? (
            searchHits.length > 0 ? (
              <div className="flex flex-col gap-0.5 pt-0.5">
                {searchHits.map((item) => (
                  <NavRow key={item.href} item={item} active={activeHref === item.href} expanded showSection />
                ))}
              </div>
            ) : (
              <p className="mt-2 px-2 text-[13px] text-rail-text opacity-70">Sin resultados</p>
            )
          ) : (
            sections.map((section) => (
              <NavSectionGroup
                key={section.title}
                title={section.title}
                icon={section.icon}
                items={section.items}
                open={expanded && openSection === section.title}
                active={section.items.some((item) => item.href === activeHref)}
                activeHref={activeHref}
                expanded={expanded}
                onToggle={() => setOpenSection((prev) => (prev === section.title ? null : section.title))}
              />
            ))
          )}
        </nav>
      </aside>
    </>
  );
}
