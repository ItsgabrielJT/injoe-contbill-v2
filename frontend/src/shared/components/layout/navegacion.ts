import {
  ArrowLeftRight,
  Banknote,
  Briefcase,
  Coins,
  CreditCard,
  ShoppingCart,
  Wallet,
  FileDown,
  FileMinus,
  FileText,
  HandCoins,
  LayoutDashboard,
  Landmark,
  Package,
  Percent,
  Receipt,
  ClipboardList,
  Settings,
  Truck,
  Users,
  type LucideIcon,
} from "lucide-react";

/*
 * Navegación del sistema. Solo rutas que existen hoy en src/app.
 * Para agregar un módulo: añade el ítem a NAV_ITEMS con su sección. Para una sección nueva
 * (p. ej. COMPRAS o CARTERA Y TESORERÍA): añádela a NAV_SECTIONS en el orden deseado.
 * Títulos y etiquetas en formato oración (texto del sistema).
 */

export type NavSection = "Inicio" | "Terceros" | "Inventario" | "Ventas" | "Compras" | "Cartera y tesorería" | "Administración";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  section: NavSection;
}

export interface NavSectionDef {
  title: NavSection;
  icon: LucideIcon;
}

export const NAV_SECTIONS: readonly NavSectionDef[] = [
  { title: "Inicio", icon: LayoutDashboard },
  { title: "Terceros", icon: Users },
  { title: "Inventario", icon: Package },
  { title: "Ventas", icon: FileText },
  { title: "Compras", icon: ShoppingCart },
  { title: "Cartera y tesorería", icon: Wallet },
  { title: "Administración", icon: Settings },
];

export const NAV_ITEMS: readonly NavItem[] = [
  { href: "/dashboard", label: "Panel", icon: LayoutDashboard, section: "Inicio" },
  { href: "/clientes", label: "Clientes", icon: Users, section: "Terceros" },
  { href: "/proveedores", label: "Proveedores", icon: Truck, section: "Terceros" },
  { href: "/productos", label: "Productos", icon: Package, section: "Inventario" },
  { href: "/movimientos", label: "Movimientos", icon: ArrowLeftRight, section: "Inventario" },
  { href: "/facturacion", label: "Facturación", icon: FileText, section: "Ventas" },
  { href: "/servicios", label: "Servicios", icon: Briefcase, section: "Ventas" },
  { href: "/compras", label: "Compras", icon: ShoppingCart, section: "Compras" },
  { href: "/comprobantes-recibidos", label: "Comprobantes recibidos", icon: FileDown, section: "Compras" },
  { href: "/notas-venta-compra", label: "Notas de venta compras", icon: Receipt, section: "Compras" },
  { href: "/notas-credito-proveedor", label: "N/C proveedor", icon: FileMinus, section: "Compras" },
  { href: "/cuentas-por-pagar", label: "Cuentas por pagar", icon: Wallet, section: "Cartera y tesorería" },
  { href: "/cuentas-por-cobrar", label: "Cuentas por cobrar", icon: HandCoins, section: "Cartera y tesorería" },
  { href: "/resumen-cartera-clientes", label: "Resumen cartera clientes", icon: ClipboardList, section: "Cartera y tesorería" },
  { href: "/resumen-cartera-proveedores", label: "Resumen cartera proveedores", icon: ClipboardList, section: "Cartera y tesorería" },
  { href: "/pagos", label: "Pagos", icon: Banknote, section: "Cartera y tesorería" },
  { href: "/cobros", label: "Cobros", icon: Coins, section: "Cartera y tesorería" },
  { href: "/configuracion", label: "Configuración", icon: Settings, section: "Administración" },
  { href: "/tipos-credito", label: "Tipos de crédito", icon: CreditCard, section: "Administración" },
  { href: "/formas-pago", label: "Formas de pago", icon: Wallet, section: "Administración" },
  { href: "/cuentas-bancarias", label: "Cuentas bancarias", icon: Landmark, section: "Administración" },
  { href: "/tipos-retencion", label: "Tipos de retención", icon: Percent, section: "Administración" },
];

export function isActivePath(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** Ítem cuya ruta coincide con el pathname; si varios coinciden, gana el href más largo. */
export function findNavItem(pathname: string): NavItem | undefined {
  let best: NavItem | undefined;
  for (const item of NAV_ITEMS) {
    if (!isActivePath(pathname, item.href)) continue;
    if (!best || item.href.length > best.href.length) best = item;
  }
  return best;
}

/** Secciones con sus ítems, sin secciones vacías. */
export function navSections(): { title: NavSection; icon: LucideIcon; items: NavItem[] }[] {
  return NAV_SECTIONS.map(({ title, icon }) => ({
    title,
    icon,
    items: NAV_ITEMS.filter((item) => item.section === title),
  })).filter((section) => section.items.length > 0);
}

/** Normaliza para búsqueda: minúsculas y sin acentos. */
export function normalizeSearch(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}
