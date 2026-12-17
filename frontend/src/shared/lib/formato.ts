/*
 * Formateadores únicos del kit compartido. Números en-US: coma para miles y punto decimal.
 * Valores nulos, vacíos o no numéricos se tratan como 0 en los montos y como "" en fechas.
 */

export type ValorNumerico = number | string | null | undefined;
export type ValorFecha = Date | string | null | undefined;

const DECIMALES_DINERO = 2;

function aNumero(value: ValorNumerico): number {
  if (value === null || value === undefined || value === "") {
    return 0;
  }
  const numero = typeof value === "number" ? value : Number(value);
  return Number.isFinite(numero) ? numero : 0;
}

function formateadorNumero(decimales: number): Intl.NumberFormat {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
  });
}

/** Monto en dólares: `$1,234.56`. */
export function formatearDinero(value: ValorNumerico): string {
  const numero = aNumero(value);
  const absoluto = formateadorNumero(DECIMALES_DINERO).format(Math.abs(numero));
  return `${numero < 0 ? "-" : ""}$${absoluto}`;
}

/** Número con separadores: `1,234.56`. */
export function formatearNumero(value: ValorNumerico, decimales = DECIMALES_DINERO): string {
  return formateadorNumero(decimales).format(aNumero(value));
}

/** Porcentaje a partir de puntos porcentuales: `12.50%` para 12.5. */
export function formatearPorcentaje(value: ValorNumerico, decimales = DECIMALES_DINERO): string {
  return `${formatearNumero(value, decimales)}%`;
}

const FECHA_SOLO_DIA = /^(\d{4})-(\d{2})-(\d{2})$/;

/** Fecha DD/MM/YYYY. "YYYY-MM-DD" se toma tal cual (sin desfase de zona horaria). */
export function formatearFecha(value: ValorFecha): string {
  if (value === null || value === undefined || value === "") {
    return "";
  }
  if (typeof value === "string") {
    const coincidencia = FECHA_SOLO_DIA.exec(value);
    if (coincidencia) {
      const [, anio, mes, dia] = coincidencia;
      return `${dia}/${mes}/${anio}`;
    }
  }
  const fecha = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(fecha.getTime())) {
    return "";
  }
  const dia = String(fecha.getDate()).padStart(2, "0");
  const mes = String(fecha.getMonth() + 1).padStart(2, "0");
  return `${dia}/${mes}/${fecha.getFullYear()}`;
}

const ZONA_HORARIA_SISTEMA = "America/Guayaquil";

const formateadorFechaHora = new Intl.DateTimeFormat("en-GB", {
  timeZone: ZONA_HORARIA_SISTEMA,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

/**
 * Fecha y hora DD/MM/YYYY HH:mm siempre en America/Guayaquil (independiente de la zona del navegador).
 * Una fecha sin hora ("YYYY-MM-DD") devuelve solo la fecha.
 */
export function formatearFechaHora(value: ValorFecha): string {
  if (value === null || value === undefined || value === "") {
    return "";
  }
  if (typeof value === "string" && FECHA_SOLO_DIA.test(value)) {
    return formatearFecha(value);
  }
  const fecha = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(fecha.getTime())) {
    return "";
  }
  const partes = formateadorFechaHora.formatToParts(fecha);
  const parte = (tipo: Intl.DateTimeFormatPartTypes) => partes.find((p) => p.type === tipo)?.value ?? "";
  return `${parte("day")}/${parte("month")}/${parte("year")} ${parte("hour")}:${parte("minute")}`;
}

/** Texto en MAYÚSCULAS para mostrar. Null o undefined devuelven null. */
export function aMayusculas(value: string | null | undefined): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  return value.toUpperCase();
}

/** Texto en formato oración (primera letra mayúscula, resto minúscula) para etiquetas del sistema. */
export function aFormatoOracion(value: string): string {
  const texto = value.toLowerCase();
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/**
 * Agrupa los miles de un monto en texto con punto decimal (sin redondear):
 * "1234567.5" → "1,234,567.5". Para mostrar mientras se escribe en money-input.
 */
export function agruparMiles(canonico: string): string {
  const negativo = canonico.startsWith("-");
  const cuerpo = negativo ? canonico.slice(1) : canonico;
  const [entero = "", decimal] = cuerpo.split(".");
  const enteroAgrupado = entero.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const resultado = decimal === undefined ? enteroAgrupado : `${enteroAgrupado}.${decimal}`;
  return `${negativo ? "-" : ""}${resultado}`;
}
