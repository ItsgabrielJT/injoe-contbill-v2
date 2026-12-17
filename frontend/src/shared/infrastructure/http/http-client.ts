import { env } from "@/config/env";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { asegurarAccessToken, renovarSesion } from "@/modules/acceso/infrastructure/renovar-sesion";
import { forzarCierreSesion } from "@/modules/acceso/infrastructure/sesion-storage";

type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export type QueryValue = string | number | boolean | null | undefined | Array<string | number>;

/** Parámetros de query. null, undefined y "" se omiten; los arrays se envían como valores repetidos. */
export type QueryParams = Record<string, QueryValue>;

interface HttpOptions {
  method?: HttpMethod;
  body?: unknown;
  token?: string | null;
  sinAuth?: boolean;
  /** Parámetros serializados en la query string. */
  params?: QueryParams;
}

const RUTAS_PUBLICAS = new Set(["/auth/login", "/auth/refresh"]);
const DEFAULT_DOWNLOAD_FILENAME = "export";
const OBJECT_URL_REVOKE_DELAY_MS = 1000;

function esRutaPublica(path: string): boolean {
  return RUTAS_PUBLICAS.has(path.split("?")[0] ?? path);
}

function construirQuery(params: QueryParams | undefined): string {
  if (!params) {
    return "";
  }
  const search = new URLSearchParams();
  for (const [clave, valor] of Object.entries(params)) {
    if (valor === null || valor === undefined || valor === "") {
      continue;
    }
    const valores = Array.isArray(valor) ? valor : [valor];
    for (const item of valores) {
      search.append(clave, String(item));
    }
  }
  return search.toString();
}

function construirUrl(path: string, params: QueryParams | undefined): string {
  const url = `${env.apiUrl}${path}`;
  const query = construirQuery(params);
  if (!query) {
    return url;
  }
  return `${url}${url.includes("?") ? "&" : "?"}${query}`;
}

/** FormData se envía tal cual: el navegador fija el Content-Type multipart con su boundary. */
function esFormData(body: unknown): body is FormData {
  return typeof FormData !== "undefined" && body instanceof FormData;
}

async function ejecutar(path: string, options: HttpOptions, token: string | null): Promise<Response> {
  const formData = esFormData(options.body);
  const headers: Record<string, string> = {};
  if (!formData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  try {
    let body: BodyInit | undefined;
    if (formData) {
      body = options.body as FormData;
    } else if (options.body) {
      body = JSON.stringify(options.body);
    }
    return await fetch(construirUrl(path, options.params), {
      method: options.method ?? "GET",
      headers,
      body,
    });
  } catch {
    throw new ApiError(0, "Error de conexión. Por favor, verifica tu conexión a internet");
  }
}

async function parsear<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detalle = typeof data.detail === "string"
      ? data.detail
      : Array.isArray(data.detail)
        ? data.detail.map((item: { msg?: string }) => item.msg).filter(Boolean).join("; ") || "No se pudo completar la solicitud"
        : "No se pudo completar la solicitud";
    throw new ApiError(response.status, detalle);
  }
  return data as T;
}

/** Petición con token y reintento tras 401. Devuelve la Response cruda (ok o no). */
async function obtenerRespuesta(path: string, options: HttpOptions): Promise<Response> {
  const publica = options.sinAuth || esRutaPublica(path);
  let token = publica ? (options.token ?? null) : await asegurarAccessToken(options.token);

  let response = await ejecutar(path, options, token);

  if (response.status === 401 && !publica) {
    try {
      const renovada = await renovarSesion();
      token = renovada.accessToken;
      response = await ejecutar(path, options, token);
    } catch {
      forzarCierreSesion();
      throw new ApiError(401, "Sesión expirada");
    }
  }

  if (response.status === 401 && !publica) {
    forzarCierreSesion();
    throw new ApiError(401, "Sesión expirada");
  }

  return response;
}

export async function httpClient<T>(path: string, options: HttpOptions = {}): Promise<T> {
  const response = await obtenerRespuesta(path, options);
  return parsear<T>(response);
}

/** GET que devuelve el cuerpo como Blob sin disparar descarga (p. ej. vista previa de PDF). */
export async function httpBlob(path: string, options: Omit<HttpOptions, "method" | "body"> = {}): Promise<Blob> {
  const response = await obtenerRespuesta(path, { ...options, method: "GET" });
  if (!response.ok) {
    await parsear<unknown>(response);
  }
  return response.blob();
}

/** GET de archivo: dispara la descarga en el navegador. El nombre sale de Content-Disposition. */
export async function httpDescargar(path: string, options: Omit<HttpOptions, "method" | "body"> = {}): Promise<void> {
  const response = await obtenerRespuesta(path, { ...options, method: "GET" });
  if (!response.ok) {
    await parsear<unknown>(response);
  }
  const blob = await response.blob();
  dispararDescarga(blob, nombreDeArchivo(response));
}

function nombreDeArchivo(response: Response): string {
  const header = response.headers.get("Content-Disposition");
  if (!header) {
    return DEFAULT_DOWNLOAD_FILENAME;
  }
  const extendido = /filename\*\s*=\s*[^']*'[^']*'([^;]+)/i.exec(header);
  if (extendido) {
    try {
      return decodeURIComponent(extendido[1].trim().replace(/^"|"$/g, ""));
    } catch {
      // Codificación inválida: se intenta el filename simple.
    }
  }
  const simple = /filename\s*=\s*"?([^";]+)"?/i.exec(header);
  return simple ? simple[1].trim() : DEFAULT_DOWNLOAD_FILENAME;
}

function dispararDescarga(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), OBJECT_URL_REVOKE_DELAY_MS);
}
