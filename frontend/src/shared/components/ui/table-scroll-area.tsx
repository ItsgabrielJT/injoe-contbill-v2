"use client"

import * as React from "react"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { cn } from "@/shared/lib/utils"
import { registerTableScrollArea, type TableScrollHandle } from "@/shared/lib/table-scroll-registry"
import { Button } from "./button"

/** Tolerancia en píxeles para bordes y comparaciones de scroll. */
const EDGE_TOLERANCE = 1
/** Salto cuando no hay columnas detectables. */
const FALLBACK_STEP = 240
/** Salto máximo: fracción del ancho visible. */
const MAX_STEP_RATIO = 0.8
const MIN_THUMB_WIDTH = 24
/** Respaldo si el navegador no emite scrollend. */
const SMOOTH_TIMEOUT_MS = 800

type PinSide = "left" | "right"

/** Lado en que la columna está realmente fija (sticky con offset), o null. */
function fixedSide(cell: HTMLElement): PinSide | null {
  const pinned = cell.dataset.pinned
  if (pinned !== "left" && pinned !== "right") return null
  const style = window.getComputedStyle(cell)
  if (style.position !== "sticky") return null
  const offset = pinned === "left" ? style.left : style.right
  return offset === "auto" ? null : pinned
}

/**
 * Posiciones de scroll donde empieza cada columna no fijada (coordenadas de contenido),
 * descontando el ancho de las columnas fijadas a la izquierda. Null si no hay encabezado.
 */
function columnStops(scroller: HTMLElement): number[] | null {
  const headRow = scroller.querySelector("table")?.tHead?.rows[0]
  if (!headRow) return null
  const scrollerRect = scroller.getBoundingClientRect()
  let fixedLeftWidth = 0
  const free: HTMLTableCellElement[] = []
  for (const cell of Array.from(headRow.cells)) {
    const side = fixedSide(cell)
    if (side === "left") fixedLeftWidth += cell.getBoundingClientRect().width
    else if (side === null) free.push(cell)
  }
  return free.map((cell) =>
    Math.max(0, cell.getBoundingClientRect().left - scrollerRect.left + scroller.scrollLeft - fixedLeftWidth),
  )
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches
}

interface TableScrollOps {
  moveBy: (dir: 1 | -1) => boolean
  moveToStart: () => boolean
  moveToEnd: () => boolean
  dragTo: (clientX: number) => void
  stopPending: () => void
  syncThumb: () => void
}

export interface TableScrollAreaProps extends Omit<React.ComponentProps<"div">, "children"> {
  children: React.ReactNode
  /** Clases del scroller (el elemento que se desplaza en horizontal). */
  scrollerClassName?: string
  /** Atributos extra del scroller (id, data-*). */
  scrollerProps?: Omit<React.ComponentProps<"div">, "className" | "ref">
  /**
   * `sticky`: la barra queda pegada al borde visible del ancestro con scroll vertical.
   * `static`: el scroller también hace scroll vertical; la barra va debajo.
   */
  barPlacement?: "sticky" | "static"
}

/**
 * Tabla con scroll horizontal propio y barra de columnas (‹ riel ›).
 * La barra es hermana del scroller para que su posición pegajosa dependa del ancestro vertical.
 */
export function TableScrollArea({
  children,
  className,
  scrollerClassName,
  scrollerProps,
  barPlacement = "sticky",
  ...containerProps
}: TableScrollAreaProps) {
  const containerRef = React.useRef<HTMLDivElement>(null)
  const scrollerRef = React.useRef<HTMLDivElement>(null)
  const trackRef = React.useRef<HTMLDivElement>(null)
  const thumbRef = React.useRef<HTMLDivElement>(null)
  const draggingRef = React.useRef(false)
  const opsRef = React.useRef<TableScrollOps | null>(null)
  const roRef = React.useRef<ResizeObserver | null>(null)
  const observedTableRef = React.useRef<HTMLTableElement | null>(null)
  // Último estado publicado: el estado de React solo cambia si el valor cambia.
  const flagsRef = React.useRef({ overflow: false, atStart: true, atEnd: true })

  const [overflow, setOverflow] = React.useState(false)
  const [atStart, setAtStart] = React.useState(true)
  const [atEnd, setAtEnd] = React.useState(true)

  React.useEffect(() => {
    const scroller = scrollerRef.current
    const container = containerRef.current
    if (!scroller || !container) return
    const el: HTMLDivElement = scroller

    let pending: number | null = null
    let timer: number | undefined

    function stopPending() {
      pending = null
      window.clearTimeout(timer)
    }

    function syncThumb() {
      const track = trackRef.current
      const thumb = thumbRef.current
      if (!track || !thumb) return
      const max = el.scrollWidth - el.clientWidth
      const size = Math.max(MIN_THUMB_WIDTH, track.clientWidth * (el.clientWidth / el.scrollWidth))
      const span = Math.max(0, track.clientWidth - size)
      const ratio = max > 0 ? Math.min(1, Math.max(0, el.scrollLeft / max)) : 0
      thumb.style.width = `${size}px`
      thumb.style.transform = `translateX(${ratio * span}px)`
    }

    function sync() {
      const max = el.scrollWidth - el.clientWidth
      const next = {
        overflow: max > EDGE_TOLERANCE,
        atStart: el.scrollLeft <= EDGE_TOLERANCE,
        atEnd: el.scrollLeft >= max - EDGE_TOLERANCE,
      }
      const prev = flagsRef.current
      if (next.overflow !== prev.overflow) setOverflow(next.overflow)
      if (next.atStart !== prev.atStart) setAtStart(next.atStart)
      if (next.atEnd !== prev.atEnd) setAtEnd(next.atEnd)
      flagsRef.current = next
      syncThumb()
    }

    function hasOverflow(): boolean {
      return el.scrollWidth - el.clientWidth > EDGE_TOLERANCE
    }

    function scrollToPos(target: number) {
      stopPending()
      if (prefersReducedMotion()) {
        el.scrollLeft = target
        return
      }
      pending = target
      timer = window.setTimeout(stopPending, SMOOTH_TIMEOUT_MS)
      el.scrollTo({ left: target, behavior: "smooth" })
    }

    function moveBy(dir: 1 | -1): boolean {
      if (!hasOverflow()) return false
      const max = el.scrollWidth - el.clientWidth
      // Desde el destino pendiente, para que pulsaciones rápidas avancen de verdad.
      const base = pending ?? el.scrollLeft
      const maxStep = el.clientWidth * MAX_STEP_RATIO
      const stops = columnStops(el)
      let target: number
      if (stops === null) {
        target = base + dir * FALLBACK_STEP
      } else if (dir > 0) {
        const next = stops.find((x) => x > base + EDGE_TOLERANCE)
        target = next !== undefined ? Math.min(next, base + maxStep) : base + maxStep
      } else {
        let prev: number | undefined
        for (const x of stops) {
          if (x < base - EDGE_TOLERANCE) prev = x
        }
        target = prev !== undefined ? Math.max(prev, base - maxStep) : base - maxStep
      }
      target = Math.min(Math.max(target, 0), max)
      if (Math.abs(target - base) < EDGE_TOLERANCE) return false
      scrollToPos(target)
      return true
    }

    function moveToStart(): boolean {
      if (!hasOverflow()) return false
      const base = pending ?? el.scrollLeft
      if (Math.abs(base) < EDGE_TOLERANCE) return false
      scrollToPos(0)
      return true
    }

    function moveToEnd(): boolean {
      if (!hasOverflow()) return false
      const max = el.scrollWidth - el.clientWidth
      const base = pending ?? el.scrollLeft
      if (max - base < EDGE_TOLERANCE) return false
      scrollToPos(max)
      return true
    }

    function dragTo(clientX: number) {
      const track = trackRef.current
      const thumb = thumbRef.current
      if (!track) return
      const max = el.scrollWidth - el.clientWidth
      const thumbWidth = thumb?.offsetWidth ?? 0
      const rect = track.getBoundingClientRect()
      const span = rect.width - thumbWidth
      if (span <= 0 || max <= 0) return
      const ratio = Math.min(1, Math.max(0, (clientX - rect.left - thumbWidth / 2) / span))
      stopPending()
      el.scrollLeft = ratio * max
    }

    function onScrollEnd() {
      // Solo se libera si se llegó al destino; un scrollend de una animación anterior no cuenta.
      if (pending !== null && Math.abs(el.scrollLeft - pending) <= EDGE_TOLERANCE) stopPending()
    }

    const ro = new ResizeObserver(() => sync())
    ro.observe(el)
    roRef.current = ro

    el.addEventListener("scroll", sync, { passive: true })
    el.addEventListener("scrollend", onScrollEnd)
    el.addEventListener("wheel", stopPending, { passive: true })
    el.addEventListener("pointerdown", stopPending, { passive: true })

    opsRef.current = { moveBy, moveToStart, moveToEnd, dragTo, stopPending, syncThumb }

    const unregister = registerTableScrollArea({
      scroller: el,
      container,
      hasOverflow,
      moveBy,
      moveToStart,
      moveToEnd,
    } satisfies TableScrollHandle)
    sync()

    return () => {
      unregister()
      stopPending()
      el.removeEventListener("scroll", sync)
      el.removeEventListener("scrollend", onScrollEnd)
      el.removeEventListener("wheel", stopPending)
      el.removeEventListener("pointerdown", stopPending)
      ro.disconnect()
      roRef.current = null
      observedTableRef.current = null
      opsRef.current = null
    }
  }, [])

  // Observa el <table> (cambia de ancho al mostrar u ocultar columnas). Se revisa en cada render
  // porque el <table> puede montarse o cambiar después.
  React.useEffect(() => {
    const scroller = scrollerRef.current
    const ro = roRef.current
    if (!scroller || !ro) return
    const table = scroller.querySelector("table")
    if (table === observedTableRef.current) return
    if (observedTableRef.current) ro.unobserve(observedTableRef.current)
    if (table) ro.observe(table)
    observedTableRef.current = table
  })

  // Al aparecer la barra, el riel aún no tiene posición: se calcula aquí.
  React.useEffect(() => {
    if (overflow) opsRef.current?.syncThumb()
  }, [overflow])

  function endDrag(track: HTMLElement, pointerId: number) {
    if (!draggingRef.current) return
    draggingRef.current = false
    if (track.hasPointerCapture(pointerId)) track.releasePointerCapture(pointerId)
  }

  const sticky = barPlacement === "sticky"

  return (
    <div ref={containerRef} {...containerProps} className={cn("relative w-full min-w-0", className)}>
      <div
        ref={scrollerRef}
        data-slot="table-scroller"
        {...scrollerProps}
        tabIndex={overflow ? 0 : undefined}
        role={overflow ? "region" : undefined}
        aria-label={overflow ? "Tabla con desplazamiento horizontal" : undefined}
        className={cn(
          "relative min-w-0 overflow-x-auto",
          sticky ? "table-scroller-hidden" : "table-scroller-static",
          overflow && "focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring/60 focus-visible:outline-none",
          scrollerClassName,
        )}
      >
        {children}
      </div>

      {overflow ? (
        <div
          data-slot="table-scroll-bar"
          onClick={(event) => event.stopPropagation()}
          style={sticky ? { bottom: "var(--table-scroll-bottom, 0px)" } : undefined}
          className={cn(
            "print:hidden flex shrink-0 items-center gap-2 border-t border-border bg-card px-2 py-1.5",
            sticky && "sticky z-[6]",
          )}
        >
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            aria-label="Ver columnas anteriores"
            aria-disabled={atStart || undefined}
            className="aria-disabled:cursor-not-allowed aria-disabled:opacity-50"
            onClick={() => opsRef.current?.moveBy(-1)}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>

          <div
            ref={trackRef}
            aria-hidden="true"
            data-base-ui-swipe-ignore=""
            className="relative h-7 min-w-0 flex-1 cursor-pointer touch-none"
            onPointerDown={(event) => {
              event.stopPropagation()
              if (event.button !== 0) return
              event.currentTarget.setPointerCapture(event.pointerId)
              draggingRef.current = true
              opsRef.current?.dragTo(event.clientX)
            }}
            onPointerMove={(event) => {
              if (draggingRef.current) opsRef.current?.dragTo(event.clientX)
            }}
            onPointerUp={(event) => endDrag(event.currentTarget, event.pointerId)}
            onPointerCancel={(event) => endDrag(event.currentTarget, event.pointerId)}
          >
            <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-muted" />
            <div
              ref={thumbRef}
              className="absolute top-1/2 left-0 h-1.5 -translate-y-1/2 rounded-full bg-muted-foreground/60"
            />
          </div>

          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            aria-label="Ver columnas siguientes"
            aria-disabled={atEnd || undefined}
            className="aria-disabled:cursor-not-allowed aria-disabled:opacity-50"
            onClick={() => opsRef.current?.moveBy(1)}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </div>
      ) : null}
    </div>
  )
}
