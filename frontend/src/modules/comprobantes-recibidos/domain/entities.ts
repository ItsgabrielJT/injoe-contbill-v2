/* Tipos del dominio de comprobantes recibidos. Contrato: .github/specs/comprobantes-recibidos.spec.md (sección 2). */

export type EstadoComprobante = "PENDIENTE" | "PROCESADO" | "HOMOLOGADO" | "REGISTRADO";

export type EstadoJob = "PENDIENTE" | "EN_CURSO" | "COMPLETADO";

export type EstadoLineaJob = "PENDIENTE" | "CREADO" | "OMITIDO" | "ERROR";

/** Resultado por archivo XML, clave de acceso o comprobante enviado. */
export type EstadoCarga = "CREADO" | "OMITIDO" | "ERROR";

export type ModoHomologacion = "producto_nuevo" | "producto_existente" | "servicio";

/** Tipo de IVA de injoe (enum TipoImpuesto). */
export type TipoImpuesto = "0" | "5" | "15" | "no_objeto" | "exento_iva";

export type TipoPersona = "PERSONA_NATURAL" | "PERSONA_JURIDICA";

export type AccionEvento =
  | "CARGAR"
  | "HOMOLOGAR"
  | "DESHACER_HOMOLOGACION"
  | "REGISTRAR_PROVEEDOR"
  | "ELIMINAR"
  | "ENVIAR_COMPRAS"
  | "RECONSULTAR_XML";

/** Fila del listado de comprobantes. */
export interface ComprobanteListItem {
  id: number;
  numeroDocumento: string;
  tipoCompra: string | null;
  fechaEmision: string;
  rucEmisor: string;
  razonSocialEmisor: string;
  /** Proveedor del punto que coincide con el RUC emisor. Null = no registrado (chip rojo). */
  proveedorId: number | null;
  esProveedor: boolean;
  identificacionReceptor: string;
  numeroAutorizacion: string;
  importeTotal: number;
  homologados: number;
  totalItems: number;
  estado: EstadoComprobante;
  compraId: number | null;
  tieneXml: boolean;
}

/** Ítem del comprobante con los campos del XML y su homologación. */
export interface ComprobanteItem {
  id: number;
  numeroLinea: number | null;
  codigoPrincipal: string | null;
  codigoAuxiliar: string | null;
  descripcion: string;
  cantidad: number;
  precioUnitario: number;
  descuento: number;
  precioSinImpuesto: number;
  tarifaIva: number;
  impuesto: number;
  codigoImpuesto: string | null;
  codigoPorcentaje: string | null;
  detallesAdicionales: { nombre: string; valor: string }[];
  homologado: boolean;
  productoId: number | null;
  productoNombre: string | null;
  productoCodigo: string | null;
  servicioId: number | null;
  servicioNombre: string | null;
  servicioCodigo: string | null;
}

export interface ComprobanteDetalle extends ComprobanteListItem {
  direccionEstablecimiento: string | null;
  valorSinImpuestos: number;
  impuestos: number;
  creadoPorNombre: string | null;
  items: ComprobanteItem[];
}

export interface ComprobantesQuery {
  page: number;
  size: number;
  fechaDesde?: string;
  fechaHasta?: string;
  estado?: EstadoComprobante;
  /** Búsqueda libre (parámetro `q`). */
  q?: string;
}

export interface Pagina<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

/** Línea con error u omitida dentro de un job de carga. */
export interface LineaJob {
  id: number;
  claveAcceso: string;
  estado: EstadoLineaJob;
  motivo: string | null;
  tipoComprobante: string | null;
}

/** Job de carga TXT. */
export interface JobImportacion {
  id: number;
  nombreArchivo: string;
  estado: EstadoJob;
  total: number;
  procesados: number;
  cargados: number;
  omitidos: number;
  errores: number;
  creadoEn: string;
  finalizadoEn: string | null;
  /** Líneas ERROR (solo en el detalle del job). */
  lineasError: LineaJob[];
}

/** Resultado por archivo XML o por clave de acceso. */
export interface ResultadoCarga {
  referencia: string;
  estado: EstadoCarga;
  motivo: string | null;
  id: number | null;
}

/** Datos para crear un producto desde un ítem (ProductoNuevoIn). */
export interface ProductoNuevoInput {
  codigo: string;
  nombre: string;
  descripcion: string | null;
  codigoBarras: string | null;
  categoriaId: number;
  unidadMedida: string;
  precioVenta: number;
  tipoImpuesto: TipoImpuesto;
  aplicaIva: boolean;
  activo: boolean;
}

/** Acción de homologación de un ítem. */
export type HomologacionInput =
  | { modo: "producto_nuevo"; producto: ProductoNuevoInput }
  | { modo: "producto_existente"; productoId: number }
  | { modo: "servicio"; servicioId: number };

export interface FilaLoteHomologacion {
  comprobanteId: number;
  itemId: number;
  homologacion: HomologacionInput;
}

/** RUC emisor que aún no es proveedor del punto (chip rojo). */
export interface EmisorNoRegistrado {
  identificacion: string;
  tipoIdentificacion: "RUC" | "CEDULA" | "PASAPORTE";
  razonSocial: string;
  direccion: string | null;
  cantidadComprobantes: number;
}

/** Fila del registro de proveedores (lote o individual). */
export interface FilaRegistroProveedor {
  identificacion: string;
  tipoPersona: TipoPersona;
  nombres: string;
  razonSocial: string | null;
  direccion: string | null;
  grupoProveedorId: number | null;
  activo: boolean;
}

export interface ResultadoFila {
  clave: string;
  ok: boolean;
  motivo: string | null;
}

export interface ResultadoEnvioCompra {
  id: number;
  ok: boolean;
  motivo: string | null;
}

export interface EventoComprobante {
  id: number;
  comprobanteId: number | null;
  numeroAutorizacion: string | null;
  accion: AccionEvento;
  usuarioNombre: string | null;
  creadoEn: string;
  valoresAnteriores: unknown;
  valoresNuevos: unknown;
}

export interface EventosQuery {
  page: number;
  size: number;
  fechaDesde?: string;
  fechaHasta?: string;
}

/** Opciones de catálogo para los selectores de homologación. */
export interface CategoriaOpcion {
  id: number;
  nombre: string;
}

export interface ProductoOpcion {
  id: number;
  codigo: string;
  nombre: string;
}

export interface ServicioOpcion {
  id: number;
  codigo: string;
  nombre: string;
}
