export interface StatusBadgeProps {
  active: boolean;
  activeLabel?: string;
  inactiveLabel?: string;
}

/** Estado activo (verde) o inactivo (gris). */
export function StatusBadge({ active, activeLabel = "Activo", inactiveLabel = "Inactivo" }: StatusBadgeProps) {
  return <span className={active ? "chip normal-case chip--success" : "chip normal-case chip--neutral"}>{active ? activeLabel : inactiveLabel}</span>;
}
