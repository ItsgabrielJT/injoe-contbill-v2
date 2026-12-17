"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";
import type { DocumentoRefCxp, TipoDocumentoCxp } from "../../domain/entities";

/** Parámetro de URL del documento abierto: "COM-12" o "NVC-7". */
export const PARAMETRO_DOCUMENTO = "doc";
const PATRON_DOCUMENTO = /^(COM|NVC)-(\d+)$/;

/** Lee ?doc=COM-12. Devuelve null si no existe o no tiene el formato esperado. */
export function parseDocumentoParam(raw: string | null): DocumentoRefCxp | null {
  const coincidencia = raw ? PATRON_DOCUMENTO.exec(raw) : null;
  if (!coincidencia) return null;
  const id = Number(coincidencia[2]);
  if (!Number.isInteger(id) || id <= 0) return null;
  return { tipo: coincidencia[1] as TipoDocumentoCxp, id };
}

export function documentoParam(ref: DocumentoRefCxp): string {
  return `${ref.tipo}-${ref.id}`;
}

/**
 * Documento abierto en el drawer, guardado en la URL. Las acciones leen la URL viva
 * (no el render) para no pisar otros parámetros de las tablas.
 */
export function useDocumentoUrl() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const documento = parseDocumentoParam(searchParams.get(PARAMETRO_DOCUMENTO));

  const actualizar = useCallback(
    (mutar: (params: URLSearchParams) => void) => {
      const params = new URLSearchParams(window.location.search);
      mutar(params);
      const query = params.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  const abrir = useCallback(
    (ref: DocumentoRefCxp) => actualizar((params) => params.set(PARAMETRO_DOCUMENTO, documentoParam(ref))),
    [actualizar],
  );

  const cerrar = useCallback(() => actualizar((params) => params.delete(PARAMETRO_DOCUMENTO)), [actualizar]);

  return { documento, abrir, cerrar };
}
