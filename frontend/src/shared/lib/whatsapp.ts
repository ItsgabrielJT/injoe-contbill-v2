import { normalizeEcPhone } from "./phone";

const COUNTRY_CODE = "593";
const MOBILE_PATTERN = /^09\d{8}$/;
const LANDLINE_PATTERN = /^0[2-7]\d{7}$/;

/**
 * Convierte un teléfono ecuatoriano (cualquier formato legacy) al número internacional de wa.me
 * (593 + número sin el 0 inicial). Devuelve null si no es un celular o fijo válido.
 */
export function toWhatsappNumber(phone: string): string | null {
  const normalized = normalizeEcPhone(phone);
  if (MOBILE_PATTERN.test(normalized) || LANDLINE_PATTERN.test(normalized)) {
    return `${COUNTRY_CODE}${normalized.slice(1)}`;
  }
  return null;
}

/** URL https://wa.me/<numero> o null si el teléfono no es válido. */
export function whatsappUrl(phone: string): string | null {
  const number = toWhatsappNumber(phone);
  return number ? `https://wa.me/${number}` : null;
}
