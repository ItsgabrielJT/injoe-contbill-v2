"use client";

import { TIPO_PERSONA_OPCIONES } from "@/modules/proveedores/domain/labels";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { Checkbox } from "@/shared/components/ui/checkbox";
import type { TipoPersona } from "../../domain/entities";
import { FormField } from "@/shared/components/form-field";
import type { ProveedorBorrador } from "./proveedor-borrador";

export interface ProveedorBorradorFieldsProps {
  borrador: ProveedorBorrador;
  /** Prefijo de ids de los campos (evita colisiones entre filas). */
  idPrefix: string;
  /** Muestra la casilla de incluir. Sin ella la fila es obligatoria (registro individual). */
  seleccionable?: boolean;
  grupoOpciones: SimpleSelectOption<number>[];
  onChange: (patch: Partial<ProveedorBorrador>) => void;
}

/** Campos del formulario de proveedores de injoe para una fila: identificación, tipo, grupo, nombre, razón social y dirección. */
export function ProveedorBorradorFields({
  borrador,
  idPrefix,
  seleccionable = false,
  grupoOpciones,
  onChange,
}: Readonly<ProveedorBorradorFieldsProps>) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        {seleccionable ? (
          <Checkbox
            checked={borrador.incluido}
            onCheckedChange={(checked) => onChange({ incluido: checked === true })}
            aria-label="Incluir proveedor"
          />
        ) : null}
        <span className="text-sm font-semibold uppercase">{borrador.identificacion}</span>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <FormField label="Tipo de persona" htmlFor={`${idPrefix}-tipo`}>
          <SimpleSelect<TipoPersona>
            id={`${idPrefix}-tipo`}
            options={TIPO_PERSONA_OPCIONES}
            value={borrador.tipoPersona}
            onChange={(next) => next !== null && onChange({ tipoPersona: next })}
          />
        </FormField>
        <FormField label="Grupo de proveedor" htmlFor={`${idPrefix}-grupo`}>
          <SimpleSelect<number>
            id={`${idPrefix}-grupo`}
            options={grupoOpciones}
            value={borrador.grupoId}
            placeholder="Sin grupo"
            clearable
            onChange={(next) => onChange({ grupoId: next })}
          />
        </FormField>
        <TextField
          id={`${idPrefix}-nombres`}
          label="Nombre"
          required
          maxLength={255}
          value={borrador.nombres}
          error={borrador.error ?? undefined}
          onChange={(event) => onChange({ nombres: event.target.value })}
        />
        <TextField
          id={`${idPrefix}-razon-social`}
          label="Razón social"
          maxLength={255}
          value={borrador.razonSocial}
          onChange={(event) => onChange({ razonSocial: event.target.value })}
        />
        <TextField
          id={`${idPrefix}-direccion`}
          label="Dirección"
          maxLength={500}
          containerClassName="md:col-span-2"
          value={borrador.direccion}
          onChange={(event) => onChange({ direccion: event.target.value })}
        />
      </div>
    </div>
  );
}
