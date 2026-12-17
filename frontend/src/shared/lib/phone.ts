const COUNTRY_PREFIX = "593";
const MOBILE_LOCAL = /^9\d{8}$/;
const LANDLINE_LOCAL = /^[2-7]\d{7}$/;

/**
 * Normaliza un teléfono ecuatoriano legacy al formato local (0XXXXXXXXX).
 * Quita todo lo que no sea dígito, el prefijo 593 y los ceros iniciales. Si queda un celular
 * (9 dígitos que empiezan con 9) o un fijo (8 dígitos que empiezan con 2-7), antepone 0.
 * Si no es normalizable devuelve los dígitos originales sin cambios (o el texto recortado si no hay dígitos).
 */
export function normalizeEcPhone(raw: string): string {
  const original = raw.replace(/\D/g, "");
  if (original === "") {
    return raw.trim();
  }

  let local = original.startsWith(COUNTRY_PREFIX) ? original.slice(COUNTRY_PREFIX.length) : original;
  local = local.replace(/^0+/, "");

  if (MOBILE_LOCAL.test(local) || LANDLINE_LOCAL.test(local)) {
    return `0${local}`;
  }
  return original;
}
