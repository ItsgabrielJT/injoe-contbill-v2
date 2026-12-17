/** Iniciales de un nombre (máximo dos letras), en MAYÚSCULAS. */
export function getInitials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  const first = parts[0][0] ?? "";
  const last = parts.length > 1 ? (parts[parts.length - 1][0] ?? "") : "";
  return `${first}${last}`.toUpperCase();
}

/** Punto de emisión: "CÓDIGO · NOMBRE". */
export function formatPuntoEmision(punto: { codigo: string; nombre: string }): string {
  return `${punto.codigo} · ${punto.nombre}`;
}
