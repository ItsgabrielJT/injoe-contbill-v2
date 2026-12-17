import {
  ArrowLeftRight,
  Banknote,
  Briefcase,
  Coins,
  CreditCard,
  ShoppingCart,
  Wallet,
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
 * Títulos y etiquetas en MAYÚSCULAS (texto del sistema).
 */

export type NavSection = "INICIO" | "TERCEROS" | "INVENTARIO" | "VENTAS" | "COMPRAS" | "CARTERA Y TESORERÍA" | "ADMINISTRACIÓN";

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
  { title: "INICIO", icon: LayoutDashboard },
  { title: "TERCEROS", icon: Users },
  { title: "INVENTARIO", icon: Package },
  { title: "VENTAS", icon: FileText },
  { title: "COMPRAS", icon: ShoppingCart },
  { title: "CARTERA Y TESORERÍA", icon: Wallet },
  { title: "ADMINISTRACIÓN", icon: Settings },
];

export const NAV_ITEMS: readonly NavItem[] = [
  { href: "/dashboard", label: "PANEL", icon: LayoutDashboard, section: "INICIO" },
  { href: "/clientes", label: "CLIENTES", icon: Users, section: "TERCEROS" },
  { href: "/proveedores", label: "PROVEEDORES", icon: Truck, section: "TERCEROS" },
  { href: "/productos", label: "PRODUCTOS", icon: Package, section: "INVENTARIO" },
  { href: "/movimientos", label: "MOVIMIENTOS", icon: ArrowLeftRight, section: "INVENTARIO" },
  { href: "/facturacion", label: "FACTURACIÓN", icon: FileText, section: "VENTAS" },
  { href: "/servicios", label: "SERVICIOS", icon: Briefcase, section: "VENTAS" },
  { href: "/compras", label: "COMPRAS", icon: ShoppingCart, section: "COMPRAS" },
  { href: "/notas-venta-compra", label: "NOTAS DE VENTA COMPRAS", icon: Receipt, section: "COMPRAS" },
  { href: "/notas-credito-proveedor", label: "N/C PROVEEDOR", icon: FileMinus, section: "COMPRAS" },
  { href: "/cuentas-por-pagar", label: "CUENTAS POR PAGAR", icon: Wallet, section: "CARTERA Y TESORERÍA" },
  { href: "/cuentas-por-cobrar", label: "CUENTAS POR COBRAR", icon: HandCoins, section: "CARTERA Y TESORERÍA" },
  { href: "/resumen-cartera-clientes", label: "RESUMEN CARTERA CLIENTES", icon: ClipboardList, section: "CARTERA Y TESORERÍA" },
  { href: "/resumen-cartera-proveedores", label: "RESUMEN CARTERA PROVEEDORES", icon: ClipboardList, section: "CARTERA Y TESORERÍA" },
  { href: "/pagos", label: "PAGOS", icon: Banknote, section: "CARTERA Y TESORERÍA" },
  { href: "/cobros", label: "COBROS", icon: Coins, section: "CARTERA Y TESORERÍA" },
  { href: "/configuracion", label: "CONFIGURACIÓN", icon: Settings, section: "ADMINISTRACIÓN" },
  { href: "/tipos-credito", label: "TIPOS DE CRÉDITO", icon: CreditCard, section: "ADMINISTRACIÓN" },
  { href: "/cuentas-bancarias", label: "CUENTAS BANCARIAS", icon: Landmark, section: "ADMINISTRACIÓN" },
  { href: "/tipos-retencion", label: "TIPOS DE RETENCIÓN", icon: Percent, section: "ADMINISTRACIÓN" },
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
