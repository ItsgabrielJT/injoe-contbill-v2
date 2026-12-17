/**
 * Registro de áreas con scroll horizontal (TableScrollArea) y atajos de teclado:
 * ← / → mueven una columna, Inicio / Fin van al principio o al final.
 * Un solo listener nativo en document, activo mientras haya áreas montadas.
 */

export interface TableScrollHandle {
  scroller: HTMLElement;
  container: HTMLElement;
  hasOverflow: () => boolean;
  /** Mueve una columna. Devuelve true si la tabla se movió. */
  moveBy: (dir: 1 | -1) => boolean;
  moveToStart: () => boolean;
  moveToEnd: () => boolean;
}

const areas = new Set<TableScrollHandle>();

const HANDLED_KEYS = new Set(["ArrowLeft", "ArrowRight", "Home", "End"]);

/** Campos y widgets donde las flechas y Inicio/Fin pertenecen al control, no a la tabla. */
const ROLES_SKIP = [
  "tab",
  "tablist",
  "menu",
  "menuitem",
  "menubar",
  "radio",
  "radiogroup",
  "slider",
  "spinbutton",
  "listbox",
  "option",
  "combobox",
  "tree",
  "grid",
  "textbox",
];
const SKIP_TARGET_SELECTOR = [
  "input",
  "textarea",
  "select",
  "[contenteditable]:not([contenteditable='false'])",
  ...ROLES_SKIP.map((role) => `[role='${role}']`),
].join(",");

/** Menús, listas y popovers: si el foco está dentro, no se usan las teclas de la tabla. */
const OPEN_MENU_SELECTOR = [
  "[role='menu']",
  "[role='listbox']",
  "[role='menubar']",
  "[role='tree']",
  "[role='combobox']",
  "[data-slot='popover-content']",
  "[data-slot='dropdown-menu-content']",
  "[data-slot='select-content']",
  "[data-slot='combobox-content']",
].join(",");

const DIALOG_SELECTOR = "[role='dialog'],[role='alertdialog']";
/** Diálogos que se están cerrando: no cuentan como superiores. */
const CLOSING_SELECTOR = "[data-ending-style],[data-closed]";

function isShown(element: Element): boolean {
  return element.getClientRects().length > 0;
}

/** Último diálogo visible en el DOM (el de más arriba). */
function topDialog(): Element | null {
  const dialogs = Array.from(document.querySelectorAll(DIALOG_SELECTOR));
  for (let i = dialogs.length - 1; i >= 0; i -= 1) {
    const dialog = dialogs[i];
    if (dialog.closest(CLOSING_SELECTOR) || !isShown(dialog)) continue;
    return dialog;
  }
  return null;
}

/**
 * Visible en pantalla: su rect corta el viewport y, en vertical, cada ancestro con scroll
 * (cuerpo del drawer o modal) que la contiene.
 */
function isInView(element: Element): boolean {
  const rect = element.getBoundingClientRect();
  if (rect.width === 0 || rect.height === 0) return false;
  if (rect.bottom <= 0 || rect.top >= window.innerHeight) return false;
  if (rect.right <= 0 || rect.left >= window.innerWidth) return false;
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    const overflowY = window.getComputedStyle(parent).overflowY;
    if (overflowY !== "auto" && overflowY !== "scroll" && overflowY !== "hidden") continue;
    if (parent.scrollHeight <= parent.clientHeight) continue;
    const box = parent.getBoundingClientRect();
    if (rect.bottom <= box.top || rect.top >= box.bottom) return false;
  }
  return true;
}

/** Orden de aparición en el documento. */
function inDomOrder(list: TableScrollHandle[]): TableScrollHandle[] {
  return [...list].sort((a, b) =>
    a.container.compareDocumentPosition(b.container) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1,
  );
}

function onKeyDown(event: KeyboardEvent): void {
  if (event.defaultPrevented || event.isComposing) return;
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (!HANDLED_KEYS.has(event.key)) return;

  const target = event.target instanceof Element ? event.target : null;
  if (target?.closest(SKIP_TARGET_SELECTOR)) return;

  const active = document.activeElement;
  if (active?.closest(OPEN_MENU_SELECTOR)) return;

  // Alcance: si hay un diálogo abierto, solo cuentan sus tablas.
  const top = topDialog();
  const candidates = inDomOrder(
    Array.from(areas).filter(
      (area) =>
        area.container.isConnected &&
        (top === null || top.contains(area.container)) &&
        isShown(area.container) &&
        area.hasOverflow(),
    ),
  );

  // Prioridad: tabla con foco, tabla bajo el mouse, primera tabla desbordada y visible en pantalla.
  const focused = candidates.find((area) => area.container.contains(active));
  const hovered = candidates.find((area) => area.container.matches(":hover"));
  const visible = candidates.find((area) => isInView(area.container));
  const area = focused ?? hovered ?? visible;
  if (!area) return;

  let moved = false;
  if (event.key === "ArrowLeft") moved = area.moveBy(-1);
  else if (event.key === "ArrowRight") moved = area.moveBy(1);
  else if (event.key === "Home") moved = area.moveToStart();
  else moved = area.moveToEnd();

  if (moved) event.preventDefault();
}

// Fase de captura: los diálogos de Base UI detienen la propagación de las flechas y no llegarían a document.
const CAPTURE = { capture: true };

/** Registra un área; devuelve la función para darla de baja. */
export function registerTableScrollArea(handle: TableScrollHandle): () => void {
  areas.add(handle);
  if (areas.size === 1) document.addEventListener("keydown", onKeyDown, CAPTURE);
  return () => {
    areas.delete(handle);
    if (areas.size === 0) document.removeEventListener("keydown", onKeyDown, CAPTURE);
  };
}
