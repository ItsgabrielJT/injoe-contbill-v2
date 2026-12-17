/** Auditoría común de los catálogos (nombres de quien registró, actualizó y eliminó). */
export interface AuditoriaCatalogo {
  creadoPor: string | null;
  creadoEn: string | null;
  actualizadoPor: string | null;
  actualizadoEn: string | null;
  eliminadoPor: string | null;
  eliminadoEn: string | null;
}

export interface RegistroCatalogo extends AuditoriaCatalogo {
  id: number;
  activo: boolean;
}

export interface PaginaCatalogo<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export type Periodicidad = "MENSUAL" | "SEMANAL";

export interface TipoCredito extends RegistroCatalogo {
  nombre: string;
  cuotas: number;
  periodicidad: Periodicidad;
  orden: number;
  aplicaVenta: boolean;
  aplicaCompra: boolean;
}

export interface TipoCreditoInput {
  nombre: string;
  cuotas: number;
  periodicidad: Periodicidad;
  orden: number;
  aplicaVenta: boolean;
  aplicaCompra: boolean;
}

export interface GrupoProveedor extends RegistroCatalogo {
  codigo: string;
  nombre: string;
  descripcion: string | null;
}

export interface GrupoProveedorInput {
  nombre: string;
  descripcion: string | null;
}

export interface Banco extends RegistroCatalogo {
  nombre: string;
}

export interface BancoInput {
  nombre: string;
}

export type TipoCuenta = "AHORROS" | "CORRIENTE";

export interface CuentaBancaria extends RegistroCatalogo {
  bancoId: number;
  bancoNombre: string | null;
  numeroCuenta: string;
  tipo: TipoCuenta;
  saldo: number;
}

export interface CuentaBancariaInput {
  bancoId: number;
  numeroCuenta: string;
  tipo: TipoCuenta;
  saldo: number;
}

export type TipoRetencionTipo = "RENTA" | "IVA";

export interface TipoRetencion extends RegistroCatalogo {
  tipo: TipoRetencionTipo;
  codigoSri: string;
  porcentaje: number;
  nombre: string;
}

export interface TipoRetencionInput {
  tipo: TipoRetencionTipo;
  codigoSri: string;
  porcentaje: number;
  nombre: string;
}

export interface FormaPago extends RegistroCatalogo {
  codigo: string;
  nombre: string;
  descripcion: string | null;
  formaPagoSriId: number | null;
  formaPagoSriCodigo: string | null;
  formaPagoSriNombre: string | null;
  aplicaVenta: boolean;
  aplicaCompra: boolean;
  esSistema: boolean;
}

export interface FormaPagoInput {
  codigo: string;
  nombre: string;
  descripcion: string | null;
  formaPagoSriId: number;
  aplicaVenta: boolean;
  aplicaCompra: boolean;
}

/** Opción del catálogo SRI de formas de pago (solo lectura). */
export interface FormaPagoSriOpcion {
  id: number;
  codigo: string;
  nombre: string;
}

export interface ParametrosListaCatalogo {
  page: number;
  size: number;
  search?: string;
  activo?: string;
  /** "campo" ascendente o "-campo" descendente (lista blanca del backend). */
  sort?: string;
  /** Filtro avanzado serializado como JSON (lista de condiciones). */
  filters?: string;
}
