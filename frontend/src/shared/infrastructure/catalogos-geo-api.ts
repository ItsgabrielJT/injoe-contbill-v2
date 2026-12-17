import { httpClient } from "@/shared/infrastructure/http/http-client";

/** Catálogo geográfico DPA (Ecuador). Los datos viven en código en el backend; no se guardan nombres en BD. */
export interface ProvinciaGeo {
  codigo: string;
  nombre: string;
}

export interface CantonGeo {
  codigo: string;
  nombre: string;
  provincia_codigo: string;
}

export interface ParroquiaGeo {
  codigo: string;
  nombre: string;
  canton_codigo: string;
}

export function listarProvinciasGeo(): Promise<ProvinciaGeo[]> {
  return httpClient<ProvinciaGeo[]>("/catalogos/geo/provincias");
}

export function listarCantonesGeo(provinciaCodigo: string): Promise<CantonGeo[]> {
  return httpClient<CantonGeo[]>("/catalogos/geo/cantones", { params: { provincia: provinciaCodigo } });
}

export function listarParroquiasGeo(cantonCodigo: string): Promise<ParroquiaGeo[]> {
  return httpClient<ParroquiaGeo[]>("/catalogos/geo/parroquias", { params: { canton: cantonCodigo } });
}

export const catalogosGeoApi = {
  listarProvincias: listarProvinciasGeo,
  listarCantones: listarCantonesGeo,
  listarParroquias: listarParroquiasGeo,
};
