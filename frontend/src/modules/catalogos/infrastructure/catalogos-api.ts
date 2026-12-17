import { httpClient } from "@/shared/infrastructure/http/http-client";
import type {
  AuditoriaCatalogo,
  Banco,
  BancoInput,
  CuentaBancaria,
  CuentaBancariaInput,
  FormaPago,
  FormaPagoInput,
  FormaPagoSriOpcion,
  GrupoProveedor,
  GrupoProveedorInput,
  PaginaCatalogo,
  ParametrosListaCatalogo,
  RegistroCatalogo,
  TipoCredito,
  TipoCreditoInput,
  TipoRetencion,
  TipoRetencionInput,
} from "@/modules/catalogos/domain/entities";

interface ListaApi<T> {
  data: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

interface DataApi<T> {
  data: T;
  message: string;
}

/** Campos de auditoría y estado que devuelven todos los catálogos. */
interface RegistroDto {
  id: number;
  activo: boolean;
  creado_por_nombre: string | null;
  creado_en: string | null;
  actualizado_por_nombre: string | null;
  actualizado_en: string | null;
  eliminado_por_nombre: string | null;
  eliminado_en: string | null;
}

interface TipoCreditoDto extends RegistroDto {
  nombre: string;
  cuotas: number;
  periodicidad: "MENSUAL" | "SEMANAL";
  orden: number;
  aplica_venta: boolean;
  aplica_compra: boolean;
}

interface GrupoProveedorDto extends RegistroDto {
  codigo: string;
  nombre: string;
  descripcion: string | null;
}

interface BancoDto extends RegistroDto {
  nombre: string;
}

interface CuentaBancariaDto extends RegistroDto {
  banco_id: number;
  banco_nombre: string | null;
  numero_cuenta: string;
  tipo: "AHORROS" | "CORRIENTE";
  saldo: number | string;
}

interface TipoRetencionDto extends RegistroDto {
  tipo: "RENTA" | "IVA";
  codigo_sri: string;
  porcentaje: number | string;
  nombre: string;
}

interface FormaPagoDto extends RegistroDto {
  codigo: string;
  nombre: string;
  descripcion: string | null;
  forma_pago_sri_id: number | null;
  forma_pago_sri_codigo: string | null;
  forma_pago_sri_nombre: string | null;
  aplica_venta: boolean;
  aplica_compra: boolean;
  es_sistema: boolean;
}

interface FormaPagoSriDto {
  id: number;
  codigo: string;
  nombre: string;
  activo: boolean;
}

interface AgenteRetencionDto {
  data: { es_agente_retencion: boolean };
  message: string;
}

/** Recurso de catálogo genérico: mismo contrato CRUD para los cinco catálogos. */
export interface RecursoCatalogo<T extends RegistroCatalogo, I> {
  ruta: string;
  listar(token: string, params: ParametrosListaCatalogo): Promise<PaginaCatalogo<T>>;
  listarTodos(token: string, opciones?: { activo?: boolean }): Promise<T[]>;
  /** Auditoría: incluye los eliminados. Misma forma de parámetros que listar. */
  listarAuditoria(token: string, params: ParametrosListaCatalogo): Promise<PaginaCatalogo<T>>;
  obtener(token: string, id: number): Promise<T>;
  crear(token: string, input: I): Promise<T>;
  actualizar(token: string, id: number, input: I): Promise<T>;
  cambiarEstado(token: string, id: number, activo: boolean): Promise<T>;
  eliminar(token: string, id: number): Promise<void>;
}

function auditoriaDesde(dto: RegistroDto): AuditoriaCatalogo & { id: number; activo: boolean } {
  return {
    id: dto.id,
    activo: dto.activo,
    creadoPor: dto.creado_por_nombre,
    creadoEn: dto.creado_en,
    actualizadoPor: dto.actualizado_por_nombre,
    actualizadoEn: dto.actualizado_en,
    eliminadoPor: dto.eliminado_por_nombre,
    eliminadoEn: dto.eliminado_en,
  };
}

function crearRecurso<TDto extends RegistroDto, T extends RegistroCatalogo, I>(
  ruta: string,
  mapear: (dto: TDto) => T,
  aBody: (input: I) => Record<string, unknown>,
): RecursoCatalogo<T, I> {
  return {
    ruta,
    async listar(token, params) {
      const respuesta = await httpClient<ListaApi<TDto>>(`${ruta}/`, {
        token,
        params: {
          page: params.page,
          size: params.size,
          search: params.search,
          activo: params.activo,
          sort: params.sort,
          filters: params.filters,
        },
      });
      return {
        items: respuesta.data.map(mapear),
        total: respuesta.total,
        page: respuesta.page,
        size: respuesta.size,
        pages: respuesta.pages,
      };
    },
    async listarAuditoria(token, params) {
      const respuesta = await httpClient<ListaApi<TDto>>(`${ruta}/auditoria`, {
        token,
        params: {
          page: params.page,
          size: params.size,
          search: params.search,
          activo: params.activo,
          sort: params.sort,
          filters: params.filters,
        },
      });
      return {
        items: respuesta.data.map(mapear),
        total: respuesta.total,
        page: respuesta.page,
        size: respuesta.size,
        pages: respuesta.pages,
      };
    },
    async listarTodos(token, opciones) {
      const items: T[] = [];
      let pagina = 1;
      let paginas = 1;
      do {
        const respuesta = await httpClient<ListaApi<TDto>>(`${ruta}/`, {
          token,
          params: { page: pagina, size: 200, activo: opciones?.activo },
        });
        items.push(...respuesta.data.map(mapear));
        paginas = respuesta.pages;
        pagina += 1;
      } while (pagina <= paginas);
      return items;
    },
    async obtener(token, id) {
      const respuesta = await httpClient<DataApi<TDto>>(`${ruta}/${id}`, { token });
      return mapear(respuesta.data);
    },
    async crear(token, input) {
      const respuesta = await httpClient<DataApi<TDto>>(`${ruta}/`, { method: "POST", token, body: aBody(input) });
      return mapear(respuesta.data);
    },
    async actualizar(token, id, input) {
      const respuesta = await httpClient<DataApi<TDto>>(`${ruta}/${id}`, { method: "PUT", token, body: aBody(input) });
      return mapear(respuesta.data);
    },
    async cambiarEstado(token, id, activo) {
      const accion = activo ? "activar" : "desactivar";
      const respuesta = await httpClient<DataApi<TDto>>(`${ruta}/${id}/${accion}`, { method: "PATCH", token });
      return mapear(respuesta.data);
    },
    async eliminar(token, id) {
      await httpClient(`${ruta}/${id}`, { method: "DELETE", token });
    },
  };
}

export const tiposCreditoApi = crearRecurso<TipoCreditoDto, TipoCredito, TipoCreditoInput>(
  "/tipos-credito",
  (dto) => ({
    ...auditoriaDesde(dto),
    nombre: dto.nombre,
    cuotas: dto.cuotas,
    periodicidad: dto.periodicidad,
    orden: dto.orden,
    aplicaVenta: dto.aplica_venta,
    aplicaCompra: dto.aplica_compra,
  }),
  (input) => ({
    nombre: input.nombre,
    cuotas: input.cuotas,
    periodicidad: input.periodicidad,
    orden: input.orden,
    aplica_venta: input.aplicaVenta,
    aplica_compra: input.aplicaCompra,
  }),
);

export const gruposProveedorApi = crearRecurso<GrupoProveedorDto, GrupoProveedor, GrupoProveedorInput>(
  "/grupos-proveedor",
  (dto) => ({
    ...auditoriaDesde(dto),
    codigo: dto.codigo,
    nombre: dto.nombre,
    descripcion: dto.descripcion,
  }),
  (input) => ({ nombre: input.nombre, descripcion: input.descripcion }),
);

export const bancosApi = crearRecurso<BancoDto, Banco, BancoInput>(
  "/bancos",
  (dto) => ({ ...auditoriaDesde(dto), nombre: dto.nombre }),
  (input) => ({ nombre: input.nombre }),
);

export const cuentasBancariasApi = crearRecurso<CuentaBancariaDto, CuentaBancaria, CuentaBancariaInput>(
  "/cuentas-bancarias",
  (dto) => ({
    ...auditoriaDesde(dto),
    bancoId: dto.banco_id,
    bancoNombre: dto.banco_nombre,
    numeroCuenta: dto.numero_cuenta,
    tipo: dto.tipo,
    saldo: Number(dto.saldo),
  }),
  (input) => ({
    banco_id: input.bancoId,
    numero_cuenta: input.numeroCuenta,
    tipo: input.tipo,
    saldo: input.saldo,
  }),
);

export const tiposRetencionApi = crearRecurso<TipoRetencionDto, TipoRetencion, TipoRetencionInput>(
  "/tipos-retencion",
  (dto) => ({
    ...auditoriaDesde(dto),
    tipo: dto.tipo,
    codigoSri: dto.codigo_sri,
    porcentaje: Number(dto.porcentaje),
    nombre: dto.nombre,
  }),
  (input) => ({
    tipo: input.tipo,
    codigo_sri: input.codigoSri,
    porcentaje: input.porcentaje,
    nombre: input.nombre,
  }),
);

export const formasPagoApi = crearRecurso<FormaPagoDto, FormaPago, FormaPagoInput>(
  "/catalogos/formas-pago",
  (dto) => ({
    ...auditoriaDesde(dto),
    codigo: dto.codigo,
    nombre: dto.nombre,
    descripcion: dto.descripcion,
    formaPagoSriId: dto.forma_pago_sri_id,
    formaPagoSriCodigo: dto.forma_pago_sri_codigo,
    formaPagoSriNombre: dto.forma_pago_sri_nombre,
    aplicaVenta: dto.aplica_venta,
    aplicaCompra: dto.aplica_compra,
    esSistema: dto.es_sistema,
  }),
  (input) => ({
    codigo: input.codigo,
    nombre: input.nombre,
    descripcion: input.descripcion,
    forma_pago_sri_id: input.formaPagoSriId,
    aplica_venta: input.aplicaVenta,
    aplica_compra: input.aplicaCompra,
  }),
);

/** Opciones SRI de formas de pago (catálogo fijo del sistema, solo activas). */
export async function listarFormasPagoSri(token: string): Promise<FormaPagoSriOpcion[]> {
  const respuesta = await httpClient<{ data: FormaPagoSriDto[] }>("/formas-pago-sri/", { token });
  return respuesta.data.filter((item) => item.activo).map((item) => ({ id: item.id, codigo: item.codigo, nombre: item.nombre }));
}

/** Interruptor EMPRESA AGENTE DE RETENCIÓN (configuración de la empresa). */
export async function obtenerAgenteRetencion(token: string): Promise<boolean> {
  const respuesta = await httpClient<AgenteRetencionDto>("/configuracion/agente-retencion", { token });
  return respuesta.data.es_agente_retencion;
}

export async function guardarAgenteRetencion(token: string, esAgente: boolean): Promise<boolean> {
  const respuesta = await httpClient<AgenteRetencionDto>("/configuracion/agente-retencion", {
    method: "PUT",
    token,
    body: { es_agente_retencion: esAgente },
  });
  return respuesta.data.es_agente_retencion;
}
