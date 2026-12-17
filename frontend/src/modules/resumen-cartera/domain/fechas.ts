/* Fechas locales en formato YYYY-MM-DD (sin desfase de zona horaria). Funciones puras. */

function aIsoLocal(fecha: Date): string {
  const anio = fecha.getFullYear();
  const mes = String(fecha.getMonth() + 1).padStart(2, "0");
  const dia = String(fecha.getDate()).padStart(2, "0");
  return `${anio}-${mes}-${dia}`;
}

/** Hoy en la zona local, YYYY-MM-DD. */
export function hoyLocal(): string {
  return aIsoLocal(new Date());
}

/** Primer día del año en curso, YYYY-MM-DD. */
export function inicioAnioLocal(): string {
  return `${new Date().getFullYear()}-01-01`;
}
