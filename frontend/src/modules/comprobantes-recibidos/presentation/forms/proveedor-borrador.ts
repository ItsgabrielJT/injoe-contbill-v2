import type { FilaRegistroProveedor, TipoPersona } from "../../domain/entities";

/** Fila editable del registro de proveedor (lote o individual). */
export interface ProveedorBorrador {
  key: string;
  identificacion: string;
  tipoPersona: TipoPersona;
  nombres: string;
  razonSocial: string;
  direccion: string;
  grupoId: number | null;
  /** Casilla de la fila: las desmarcadas no se envían. */
  incluido: boolean;
  error: string | null;
}

/** Datos del emisor que prellenan la fila (XML o lista de no registrados). */
export interface DatosEmisor {
  identificacion: string;
  razonSocial: string | null;
  direccion: string | null;
}

/** Tipo de persona por longitud de la identificación: 10 dígitos natural, el resto jurídica. */
function tipoPersonaDe(identificacion: string): TipoPersona {
  return identificacion.trim().length === 10 ? "PERSONA_NATURAL" : "PERSONA_JURIDICA";
}

/** Fila prellenada con identificación, razón social y dirección del XML (datos del usuario en MAYÚSCULAS). */
export function borradorDesdeEmisor(emisor: DatosEmisor): ProveedorBorrador {
  const razonSocial = (emisor.razonSocial ?? "").toUpperCase();
  return {
    key: emisor.identificacion,
    identificacion: emisor.identificacion,
    tipoPersona: tipoPersonaDe(emisor.identificacion),
    nombres: razonSocial,
    razonSocial,
    direccion: (emisor.direccion ?? "").toUpperCase(),
    grupoId: null,
    incluido: true,
    error: null,
  };
}

/** Validación de campos obligatorios de la fila (mensaje de campo, null si es válida). */
export function errorBorrador(borrador: ProveedorBorrador): string | null {
  if (borrador.nombres.trim().length < 2) return "El nombre es obligatorio";
  return null;
}

export function aRegistroProveedor(borrador: ProveedorBorrador): FilaRegistroProveedor {
  return {
    identificacion: borrador.identificacion,
    tipoPersona: borrador.tipoPersona,
    nombres: borrador.nombres.trim(),
    razonSocial: borrador.razonSocial.trim() || null,
    direccion: borrador.direccion.trim() || null,
    grupoProveedorId: borrador.grupoId,
    activo: true,
  };
}
