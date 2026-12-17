"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { cn } from "@/shared/lib/utils";
import { navSections, normalizeSearch, type NavItem } from "./navegacion";
import { NAVIGATE_START_EVENT } from "./route-progress";

interface PaletteGroup {
  title: string;
  items: NavItem[];
}

/** Módulos agrupados por sección, filtrados por el texto buscado. */
function filterGroups(sections: { title: string; items: NavItem[] }[], query: string): PaletteGroup[] {
  const q = normalizeSearch(query.trim());
  return sections
    .map((section) => {
      const sectionMatches = normalizeSearch(section.title).includes(q);
      const items = section.items.filter((item) => !q || sectionMatches || normalizeSearch(item.label).includes(q));
      return { title: section.title, items };
    })
    .filter((group) => group.items.length > 0);
}

/**
 * Buscador de módulos. Se abre con Ctrl+K / ⌘K o con el evento "app:open-palette" (botón del header).
 */
export function CommandPalette() {
  const router = useRouter();
  const sections = navSections();
  const [open, setOpenState] = useState(false);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const openRef = useRef(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const activeItemRef = useRef<HTMLButtonElement>(null);

  const setOpen = useCallback((value: boolean) => {
    openRef.current = value;
    setOpenState(value);
  }, []);

  /** Cerrar siempre limpia el texto y el resaltado. */
  const close = useCallback(() => {
    setQuery("");
    setIndex(0);
    setOpen(false);
  }, [setOpen]);

  const groups = useMemo(() => filterGroups(sections, query), [sections, query]);
  const flatItems = useMemo(() => groups.flatMap((group) => group.items), [groups]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (openRef.current) {
          close();
        } else {
          setOpen(true);
        }
      }
    }
    function handleOpenEvent() {
      setOpen(true);
    }
    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("app:open-palette", handleOpenEvent);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("app:open-palette", handleOpenEvent);
    };
  }, [close, setOpen]);

  useEffect(() => {
    if (!open) return;
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") close();
    }
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [open, close]);

  // Enfoque del input: reintenta con requestAnimationFrame hasta que el nodo esté montado.
  useEffect(() => {
    if (!open) return;
    let frame = 0;
    let attempts = 0;
    function tryFocus() {
      const input = inputRef.current;
      if (input) {
        input.focus();
        if (document.activeElement === input) return;
      }
      attempts += 1;
      if (attempts < 60) frame = requestAnimationFrame(tryFocus);
    }
    tryFocus();
    return () => cancelAnimationFrame(frame);
  }, [open]);

  useEffect(() => {
    if (open) activeItemRef.current?.scrollIntoView({ block: "nearest" });
  }, [index, open, flatItems.length]);

  if (!open) return null;

  const activeIndex = Math.min(index, Math.max(flatItems.length - 1, 0));

  function go(href: string) {
    window.dispatchEvent(new CustomEvent(NAVIGATE_START_EVENT, { detail: { href } }));
    router.push(href);
    close();
  }

  function handleInputKeyDown(event: ReactKeyboardEvent<HTMLInputElement>) {
    const total = flatItems.length;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (total > 0) setIndex((activeIndex + 1) % total);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (total > 0) setIndex((activeIndex - 1 + total) % total);
    } else if (event.key === "Enter") {
      event.preventDefault();
      const target = flatItems[activeIndex];
      if (target) go(target.href);
    }
  }

  // Posición global de la primera fila de cada grupo, para mapear fila -> índice plano.
  const groupStarts = groups.reduce<number[]>((starts, group, position) => {
    const previous = position === 0 ? 0 : starts[position - 1] + groups[position - 1].items.length;
    return [...starts, previous];
  }, []);

  return (
    <div className="fixed inset-0 z-[70]">
      <button
        type="button"
        aria-label="Cerrar buscador"
        tabIndex={-1}
        onClick={close}
        className="absolute inset-0 cursor-default bg-black/35 backdrop-blur-sm"
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Buscar módulo"
        className="absolute top-[12vh] left-1/2 flex max-h-[70vh] w-[min(640px,calc(100vw-32px))] -translate-x-1/2 flex-col overflow-hidden rounded-[20px] border border-border bg-card shadow-[0_1px_2px_rgba(20,20,20,.04),0_8px_24px_rgba(20,20,20,.05)] max-sm:top-[8vh]"
      >
        <div className="relative flex-none border-b border-border">
          <Search className="pointer-events-none absolute top-1/2 left-5 size-5 -translate-y-1/2 text-muted-foreground" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setIndex(0);
            }}
            onKeyDown={handleInputKeyDown}
            placeholder="BUSCAR MÓDULO…"
            autoComplete="off"
            aria-controls="command-palette-list"
            aria-label="Buscar módulo"
            className="h-[60px] w-full bg-transparent pr-5 pl-14 text-lg uppercase outline-none placeholder:text-muted-foreground"
          />
        </div>

        <div id="command-palette-list" role="listbox" className="scroll-thin min-h-0 flex-1 overflow-y-auto p-2">
          {flatItems.length === 0 ? (
            <p className="p-7 text-center text-sm text-muted-foreground uppercase">SIN RESULTADOS</p>
          ) : (
            groups.map((group, groupIndex) => (
              <div key={group.title}>
                <p className="px-3 pt-2.5 pb-1.5 text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">
                  {group.title}
                </p>
                {group.items.map((item, itemIndex) => {
                  const position = (groupStarts[groupIndex] ?? 0) + itemIndex;
                  const highlighted = position === activeIndex;
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.href}
                      ref={highlighted ? activeItemRef : undefined}
                      type="button"
                      role="option"
                      aria-selected={highlighted}
                      onMouseMove={() => {
                        if (!highlighted) setIndex(position);
                      }}
                      onClick={() => go(item.href)}
                      className={cn(
                        "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm uppercase transition-colors",
                        highlighted ? "bg-primary-soft text-primary" : "text-foreground",
                      )}
                    >
                      <Icon className="size-5 flex-none" />
                      <span className="min-w-0 flex-1 truncate">{item.label}</span>
                      <span
                        className={cn(
                          "ml-auto text-xs whitespace-nowrap uppercase",
                          highlighted ? "text-primary" : "text-muted-foreground",
                        )}
                      >
                        {group.title}
                      </span>
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        <div className="flex flex-none flex-wrap gap-1.5 border-t border-border bg-card-2 px-5 py-3 text-xs text-muted-foreground uppercase">
          ↑↓ NAVEGAR · ENTER ABRIR · ESC CERRAR
        </div>
      </div>
    </div>
  );
}
