/* Estado de revisión de una importación XML / RIDE. Funciones puras: sin React ni llamadas HTTP. */
import type {
  ConfirmarImportacionInput,
  LineaImportada,
  OrigenSugerencia,
  TipoImpuesto,
  TotalesImportados,
  VistaPreviaImportacion,
} from "../../domain/entities";

/** Producto o servicio elegido para homologar una línea. */
export interface HomologacionElegida {
  tipo: "PRODUCTO" | "SERVICIO";
  id: number;
  nombre: string;
}

/** Línea editable. Los números van como texto mientras se escriben. */
export interface LineaBorrador {
  clave: string;
  codigo: string;
  descripcion: string;
  cantidad: string;
  precioUnitario: string;
  descuentoPorcentaje: string;
  tipoImpuesto: TipoImpuesto | null;
  homologacion: HomologacionElegida | null;
  origen: OrigenSugerencia | null;
  bodegaId: number | null;
  recordar: boolean;
}

/** Proveedor nuevo editable antes de confirmar. */
export interface ProveedorNuevoBorrador {
  identificacion: string;
  nombres: string;
  razonSocial: string;
  tipoPersona: string;
  direccion: string;
  telefono: string;
  correo: string;
}

export interface BorradorImportacion {
  proveedorNuevo: ProveedorNuevoBorrador | null;
  bodegaId: number | null;
  tipoCreditoId: number | null;
  sustentoTributarioId: number | null;
  notas: string;
  lineas: LineaBorrador[];
}

const TASA_IVA: Record<string, number> = { "15": 0.15, "5": 0.05 };

function redondear(valor: number): number {
  return Math.round((valor + Number.EPSILON) * 100) / 100;
}

/** Texto numérico a número; vacío o no numérico cuenta como 0. */
export function aNumeroBorrador(texto: string): number {
  if (texto.trim() === "") return 0;
  const numero = Number(texto.replace(/,/g, ""));
  return Number.isFinite(numero) ? numero : 0;
}

function aTextoOVacio(valor: string | null | undefined): string {
  return valor ?? "";
}

function homologacionDesdeSugerencia(linea: LineaImportada): HomologacionElegida | null {
  const { productoId, servicioId, nombre } = linea.sugerencia;
  const etiqueta = nombre ?? linea.descripcion;
  if (productoId !== null) return { tipo: "PRODUCTO", id: productoId, nombre: etiqueta };
  if (servicioId !== null) return { tipo: "SERVICIO", id: servicioId, nombre: etiqueta };
  return null;
}

export function lineaDesdeImportada(linea: LineaImportada): LineaBorrador {
  const origen = linea.sugerencia.origen;
  return {
    clave: `xml-${linea.indice}`,
    codigo: aTextoOVacio(linea.codigoPrincipal),
    descripcion: linea.descripcion,
    cantidad: String(linea.cantidad),
    precioUnitario: String(linea.precioUnitario),
    descuentoPorcentaje: String(linea.descuentoPorcentaje),
    tipoImpuesto: linea.tipoImpuesto,
    homologacion: homologacionDesdeSugerencia(linea),
    origen,
    bodegaId: null,
    // Por defecto se recuerda salvo que la homologación venga de la tabla guardada.
    recordar: origen !== "TABLA",
  };
}

export function lineaManual(clave: string): LineaBorrador {
  return {
    clave,
    codigo: "",
    descripcion: "",
    cantidad: "1",
    precioUnitario: "",
    descuentoPorcentaje: "0",
    tipoImpuesto: null,
    homologacion: null,
    origen: null,
    bodegaId: null,
    recordar: true,
  };
}

export function crearBorrador(previa: VistaPreviaImportacion): BorradorImportacion {
  const nuevo = previa.proveedorNuevo;
  return {
    proveedorNuevo: nuevo
      ? {
          identificacion: nuevo.identificacion,
          nombres: nuevo.nombres,
          razonSocial: aTextoOVacio(nuevo.razonSocial),
          tipoPersona: aTextoOVacio(nuevo.tipoPersona),
          direccion: "",
          telefono: "",
          correo: "",
        }
      : null,
    bodegaId: null,
    tipoCreditoId: null,
    sustentoTributarioId: null,
    notas: "",
    lineas: previa.lineas.map(lineaDesdeImportada),
  };
}

/** Totales calculados con las líneas editadas, con la misma agrupación que el XML. */
export function calcularTotales(lineas: LineaBorrador[]): TotalesImportados {
  const acumulado = {
    subtotal15: 0,
    subtotal5: 0,
    subtotal0: 0,
    subtotalObjeto: 0,
    subtotalExento: 0,
    descuento: 0,
  };
  for (const linea of lineas) {
    const bruto = aNumeroBorrador(linea.cantidad) * aNumeroBorrador(linea.precioUnitario);
    const descuento = bruto * (aNumeroBorrador(linea.descuentoPorcentaje) / 100);
    const base = bruto - descuento;
    acumulado.descuento = redondear(acumulado.descuento + descuento);
    switch (linea.tipoImpuesto) {
      case "15":
        acumulado.subtotal15 = redondear(acumulado.subtotal15 + base);
        break;
      case "5":
        acumulado.subtotal5 = redondear(acumulado.subtotal5 + base);
        break;
      case "0":
        acumulado.subtotal0 = redondear(acumulado.subtotal0 + base);
        break;
      case "no_objeto":
        acumulado.subtotalObjeto = redondear(acumulado.subtotalObjeto + base);
        break;
      case "exento_iva":
        acumulado.subtotalExento = redondear(acumulado.subtotalExento + base);
        break;
      default:
        break;
    }
  }
  const iva15 = redondear(acumulado.subtotal15 * TASA_IVA["15"]);
  const iva5 = redondear(acumulado.subtotal5 * TASA_IVA["5"]);
  const total = redondear(
    acumulado.subtotal15 + acumulado.subtotal5 + acumulado.subtotal0 + acumulado.subtotalObjeto + acumulado.subtotalExento + iva15 + iva5,
  );
  return {
    subtotal15: acumulado.subtotal15,
    iva15,
    subtotal5: acumulado.subtotal5,
    iva5,
    subtotal0: acumulado.subtotal0,
    subtotalObjeto: acumulado.subtotalObjeto,
    subtotalExento: acumulado.subtotalExento,
    descuento: acumulado.descuento,
    total,
  };
}

/** Primer error de la revisión (en MAYÚSCULAS) o null si se puede confirmar. */
export function validarBorrador(previa: VistaPreviaImportacion, borrador: BorradorImportacion): string | null {
  if (previa.proveedor === null && borrador.proveedorNuevo === null) {
    return "Seleccione o registre un proveedor.";
  }
  if (borrador.proveedorNuevo !== null) {
    if (borrador.proveedorNuevo.identificacion.trim() === "") return "LA IDENTIFICACIÓN DEL PROVEEDOR ES OBLIGATORIA.";
    if (borrador.proveedorNuevo.nombres.trim() === "") return "LOS NOMBRES DEL PROVEEDOR SON OBLIGATORIOS.";
  }
  for (const [indice, linea] of borrador.lineas.entries()) {
    const numero = indice + 1;
    if (linea.descripcion.trim() === "") return `Línea ${numero}: la descripción es obligatoria.`;
    if (aNumeroBorrador(linea.cantidad) <= 0) return `Línea ${numero}: la cantidad debe ser mayor a cero.`;
    if (aNumeroBorrador(linea.precioUnitario) < 0) return `Línea ${numero}: el precio no puede ser negativo.`;
    const descuento = aNumeroBorrador(linea.descuentoPorcentaje);
    if (descuento < 0 || descuento > 100) return `Línea ${numero}: el descuento debe estar entre 0 y 100.`;
    if (linea.tipoImpuesto === null) return `Línea ${numero}: seleccione el impuesto.`;
    if (linea.homologacion === null) return `Línea ${numero}: elija producto o servicio.`;
  }
  return null;
}

/** Cuerpo de confirmación a partir de la vista previa y de la revisión. Asume validarBorrador sin error. */
export function construirConfirmacion(previa: VistaPreviaImportacion, borrador: BorradorImportacion): ConfirmarImportacionInput {
  const nuevo = borrador.proveedorNuevo;
  return {
    xmlContent: previa.xmlContent,
    claveAcceso: previa.claveAcceso,
    numeroAutorizacion: previa.numeroAutorizacion,
    fechaAutorizacionSri: previa.fechaAutorizacionSri,
    numeroDocumento: previa.numeroDocumento,
    fechaEmision: previa.fechaEmision,
    proveedorId: previa.proveedor?.id ?? null,
    proveedorNuevo: nuevo
      ? {
          identificacion: nuevo.identificacion.trim(),
          nombres: nuevo.nombres.trim(),
          razonSocial: nuevo.razonSocial.trim() || null,
          tipoPersona: nuevo.tipoPersona.trim() || null,
          direccion: nuevo.direccion.trim() || null,
          telefono: nuevo.telefono.trim() || null,
          correo: nuevo.correo.trim() || null,
        }
      : null,
    bodegaId: borrador.bodegaId,
    tipoCreditoId: borrador.tipoCreditoId,
    sustentoTributarioId: borrador.sustentoTributarioId,
    notas: borrador.notas.trim() || null,
    lineas: borrador.lineas.map((linea) => ({
      codigoPrincipal: linea.codigo.trim() || null,
      descripcion: linea.descripcion.trim(),
      cantidad: aNumeroBorrador(linea.cantidad),
      precioUnitario: aNumeroBorrador(linea.precioUnitario),
      descuentoPorcentaje: aNumeroBorrador(linea.descuentoPorcentaje),
      tipoImpuesto: linea.tipoImpuesto as TipoImpuesto,
      productoId: linea.homologacion?.tipo === "PRODUCTO" ? linea.homologacion.id : null,
      servicioId: linea.homologacion?.tipo === "SERVICIO" ? linea.homologacion.id : null,
      bodegaId: linea.bodegaId,
      recordarHomologacion: linea.recordar,
    })),
  };
}
