/*
 * Validaciones de dominio para Proveedores.
 * Replican las reglas del backend (cédula módulo 10, RUC SRI, pasaporte, email, teléfono).
 */

import { normalizeEcPhone } from "@/shared/lib/phone";
import type { IdentificationType } from "./entities";

const DIGITS_10 = /^[0-9]{10}$/;
const DIGITS_13 = /^[0-9]{13}$/;
const PASSPORT = /^[A-Za-z0-9]{5,13}$/;
const EMAIL = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;
const EC_PHONE = /^09\d{8}$|^0[2-7]\d{7}$/;
const CLEAN_INTL_PHONE = /^\d{7,15}$/;

const MODULE10_COEFFICIENTS = [2, 1, 2, 1, 2, 1, 2, 1, 2] as const;

function isValidProvince(digits: string): boolean {
  const province = Number(digits.slice(0, 2));
  return (province >= 1 && province <= 24) || province === 30;
}

function isModule10Valid(digits: string): boolean {
  let total = 0;
  for (let index = 0; index < 9; index += 1) {
    let product = Number(digits[index]) * MODULE10_COEFFICIENTS[index];
    if (product > 9) {
      product -= 9;
    }
    total += product;
  }
  const verifier = (10 - (total % 10)) % 10;
  return verifier === Number(digits[9]);
}

function moduleElevenVerifier(digits: string, coefficients: readonly number[]): number | null {
  let total = 0;
  for (let index = 0; index < digits.length; index += 1) {
    total += Number(digits[index]) * coefficients[index];
  }
  const remainder = total % 11;
  const verifier = remainder === 0 ? 0 : 11 - remainder;
  return verifier === 10 ? null : verifier;
}

export function isValidCedula(value: string): boolean {
  if (!DIGITS_10.test(value) || !isValidProvince(value) || Number(value[2]) >= 6) {
    return false;
  }
  return isModule10Valid(value);
}

export function isValidRuc(value: string): boolean {
  if (!DIGITS_13.test(value) || !isValidProvince(value) || value.endsWith("000")) {
    return false;
  }
  const third = Number(value[2]);
  if (third < 6) {
    return isValidCedula(value.slice(0, 10));
  }
  if (third === 9) {
    const verifier = moduleElevenVerifier(value.slice(0, 9), [4, 3, 2, 7, 6, 5, 4, 3, 2]);
    return verifier !== null && verifier === Number(value[9]);
  }
  if (third === 6) {
    const verifier = moduleElevenVerifier(value.slice(0, 8), [3, 2, 7, 6, 5, 4, 3, 2]);
    return verifier !== null && verifier === Number(value[8]);
  }
  return false;
}

export function isValidPassport(value: string): boolean {
  return PASSPORT.test(value);
}

export function isValidIdentificationByType(type: IdentificationType, rawValue: string): boolean {
  const value = rawValue.trim();
  if (type === "CEDULA") {
    return isValidCedula(value);
  }
  if (type === "RUC") {
    return isValidRuc(value);
  }
  return isValidPassport(value);
}

export function identificationValidationMessage(type: IdentificationType): string {
  if (type === "CEDULA") {
    return "Ingresa una cédula ecuatoriana válida de 10 dígitos";
  }
  if (type === "RUC") {
    return "Ingresa un RUC ecuatoriano válido de 13 dígitos";
  }
  return "Ingresa un pasaporte alfanumérico válido (5 a 13 caracteres)";
}

export function isValidEmail(value: string): boolean {
  return EMAIL.test(value.trim());
}

/** Acepta teléfono ecuatoriano normalizado o número limpio de 7 a 15 dígitos. */
export function isValidSupplierPhone(value: string): boolean {
  const trimmed = value.trim();
  if (trimmed === "") {
    return true;
  }
  const normalized = normalizeEcPhone(trimmed);
  if (EC_PHONE.test(normalized)) {
    return true;
  }
  const digitsOnly = trimmed.replace(/\D/g, "");
  return CLEAN_INTL_PHONE.test(digitsOnly);
}
