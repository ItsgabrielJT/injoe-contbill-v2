"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { FormField } from "@/shared/components/form-field";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { catalogosGeoApi } from "@/shared/infrastructure/catalogos-geo-api";

export interface UbicacionSelectsValue {
  provinciaCodigo: string | null;
  cantonCodigo: string | null;
  parroquiaCodigo: string | null;
}

export interface UbicacionSelectsProps {
  value: UbicacionSelectsValue;
  onChange: (patch: Partial<UbicacionSelectsValue>) => void;
  disabled?: boolean;
  /** Prefijo de los ids de los selects (accesibilidad y pruebas). */
  idPrefix?: string;
  /** Clase para el contenedor del grid. */
  className?: string;
}

const STALE_CATALOGO_MS = Number.POSITIVE_INFINITY;

/**
 * Provincia → cantón → parroquia encadenados sobre el catálogo DPA (/catalogos/geo).
 * Al cambiar un nivel se limpian los niveles hijos.
 */
export function UbicacionSelects({ value, onChange, disabled = false, idPrefix = "ubicacion", className }: Readonly<UbicacionSelectsProps>) {
  const { provinciaCodigo, cantonCodigo, parroquiaCodigo } = value;

  const provinciasQuery = useQuery({
    queryKey: ["catalogos-geo", "provincias"],
    queryFn: () => catalogosGeoApi.listarProvincias(),
    staleTime: STALE_CATALOGO_MS,
  });

  const cantonesQuery = useQuery({
    queryKey: ["catalogos-geo", "cantones", provinciaCodigo],
    queryFn: () => catalogosGeoApi.listarCantones(provinciaCodigo ?? ""),
    enabled: Boolean(provinciaCodigo),
    staleTime: STALE_CATALOGO_MS,
  });

  const parroquiasQuery = useQuery({
    queryKey: ["catalogos-geo", "parroquias", cantonCodigo],
    queryFn: () => catalogosGeoApi.listarParroquias(cantonCodigo ?? ""),
    enabled: Boolean(cantonCodigo),
    staleTime: STALE_CATALOGO_MS,
  });

  const opcionesProvincia = useMemo<SimpleSelectOption<string>[]>(
    () => (provinciasQuery.data ?? []).map((item) => ({ value: item.codigo, label: item.nombre })),
    [provinciasQuery.data],
  );

  const opcionesCanton = useMemo<SimpleSelectOption<string>[]>(
    () => (cantonesQuery.data ?? []).map((item) => ({ value: item.codigo, label: item.nombre })),
    [cantonesQuery.data],
  );

  const opcionesParroquia = useMemo<SimpleSelectOption<string>[]>(
    () => (parroquiasQuery.data ?? []).map((item) => ({ value: item.codigo, label: item.nombre })),
    [parroquiasQuery.data],
  );

  return (
    <div className={className ?? "grid gap-4 md:grid-cols-3"}>
      <FormField label="Provincia" htmlFor={`${idPrefix}-provincia`}>
        <SimpleSelect<string>
          id={`${idPrefix}-provincia`}
          options={opcionesProvincia}
          value={provinciaCodigo}
          disabled={disabled || provinciasQuery.isLoading}
          placeholder={provinciasQuery.isLoading ? "Cargando provincias…" : "Selecciona una provincia"}
          clearable
          onChange={(siguiente) => onChange({ provinciaCodigo: siguiente, cantonCodigo: null, parroquiaCodigo: null })}
        />
      </FormField>

      <FormField label="Cantón" htmlFor={`${idPrefix}-canton`}>
        <SimpleSelect<string>
          id={`${idPrefix}-canton`}
          options={opcionesCanton}
          value={cantonCodigo}
          disabled={disabled || !provinciaCodigo}
          placeholder={provinciaCodigo ? "Selecciona un cantón" : "Primero selecciona una provincia"}
          clearable
          onChange={(siguiente) => onChange({ cantonCodigo: siguiente, parroquiaCodigo: null })}
        />
      </FormField>

      <FormField label="Parroquia" htmlFor={`${idPrefix}-parroquia`}>
        <SimpleSelect<string>
          id={`${idPrefix}-parroquia`}
          options={opcionesParroquia}
          value={parroquiaCodigo}
          disabled={disabled || !cantonCodigo}
          placeholder={cantonCodigo ? "Selecciona una parroquia" : "Primero selecciona un cantón"}
          clearable
          onChange={(siguiente) => onChange({ parroquiaCodigo: siguiente })}
        />
      </FormField>
    </div>
  );
}
