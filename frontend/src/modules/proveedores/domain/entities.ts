export type TipoPersona = "PERSONA_NATURAL" | "PERSONA_JURIDICA";

export type IdentificationType = "CEDULA" | "RUC" | "PASAPORTE";

/** Tipo de retención asignado a un proveedor (resumen del catálogo). */
export interface TipoRetencionProveedor {
  id: number;
  tipo: string;
  codigoSri: string;
  porcentaje: string;
  nombre: string;
}

export interface Proveedor {
  id: number;
  identificacion: string;
  nombres: string;
  tipoPersona: TipoPersona;
  razonSocial: string | null;
  direccion: string | null;
  telefono: string | null;
  correo: string | null;
  provinciaCodigo: string | null;
  provinciaNombre: string | null;
  cantonCodigo: string | null;
  cantonNombre: string | null;
  parroquiaCodigo: string | null;
  parroquiaNombre: string | null;
  tiposRetencion: TipoRetencionProveedor[];
  notas: string | null;
  activo: boolean;
  grupoProveedorId: number | null;
  grupoProveedorNombre: string | null;
  creadoEn: string | null;
  actualizadoEn: string | null;
}

export interface PrecioProveedor {
  id: number;
  proveedorId: number;
  precioCompra: number;
  esPrincipal: boolean;
  proveedorNombres: string | null;
  proveedorIdentificacion: string | null;
  productoId: number | null;
  servicioId: number | null;
}

export interface ProveedorInput {
  identificacion: string;
  nombres: string;
  tipo_persona?: TipoPersona;
  razon_social?: string | null;
  direccion?: string | null;
  telefono?: string | null;
  correo?: string | null;
  provincia_codigo?: string | null;
  canton_codigo?: string | null;
  parroquia_codigo?: string | null;
  tipos_retencion_ids?: number[];
  notas?: string | null;
  activo?: boolean;
  grupo_proveedor_id?: number | null;
}
