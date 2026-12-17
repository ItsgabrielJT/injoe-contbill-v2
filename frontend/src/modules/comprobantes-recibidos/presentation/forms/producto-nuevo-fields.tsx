"use client";

import { TIPOS_IMPUESTO } from "@/modules/inventario/domain/entities";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { Label } from "@/shared/components/ui/label";
import { Switch } from "@/shared/components/ui/switch";
import type { TipoImpuesto } from "../../domain/entities";
import type { ProductoNuevoValores } from "./producto-nuevo";

export interface ProductoNuevoFieldsProps {
  valores: ProductoNuevoValores;
  /** Prefijo de los ids de los campos (evita colisiones entre filas). */
  idPrefix: string;
  categorias: SimpleSelectOption<number>[];
  onChange: (patch: Partial<ProductoNuevoValores>) => void;
}

/** Campos de un producto nuevo (formulario de inventario, versión de homologación). Categoría obligatoria. */
export function ProductoNuevoFields({ valores, idPrefix, categorias, onChange }: Readonly<ProductoNuevoFieldsProps>) {
  const impuestoOpciones: SimpleSelectOption<TipoImpuesto>[] = TIPOS_IMPUESTO.map((item) => ({
    value: item.value,
    label: item.label,
  }));

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <TextField
        id={`${idPrefix}-codigo`}
        label="Código"
        required
        maxLength={20}
        value={valores.codigo}
        onChange={(event) => onChange({ codigo: event.target.value })}
      />
      <TextField
        id={`${idPrefix}-nombre`}
        label="Nombre"
        required
        maxLength={255}
        value={valores.nombre}
        onChange={(event) => onChange({ nombre: event.target.value })}
      />
      <FormField label="Categoría" htmlFor={`${idPrefix}-categoria`} required>
        <SimpleSelect<number>
          id={`${idPrefix}-categoria`}
          options={categorias}
          value={valores.categoriaId}
          placeholder="Seleccionar categoría"
          ariaInvalid={valores.categoriaId === null}
          onChange={(next) => onChange({ categoriaId: next })}
        />
      </FormField>
      <TextField
        id={`${idPrefix}-unidad`}
        label="Unidad de medida"
        required
        maxLength={20}
        value={valores.unidadMedida}
        onChange={(event) => onChange({ unidadMedida: event.target.value })}
      />
      <FormField label="Tipo de IVA" htmlFor={`${idPrefix}-impuesto`} required>
        <SimpleSelect<TipoImpuesto>
          id={`${idPrefix}-impuesto`}
          options={impuestoOpciones}
          value={valores.tipoImpuesto}
          placeholder="Seleccionar tipo de IVA"
          onChange={(next) => onChange({ tipoImpuesto: next })}
        />
      </FormField>
      <FormField label="Precio de venta" htmlFor={`${idPrefix}-precio`}>
        <MoneyInput
          id={`${idPrefix}-precio`}
          value={valores.precioVenta}
          onChange={(next) => onChange({ precioVenta: next })}
        />
      </FormField>
      <TextField
        id={`${idPrefix}-codigo-barras`}
        label="Código de barras"
        maxLength={50}
        value={valores.codigoBarras}
        onChange={(event) => onChange({ codigoBarras: event.target.value })}
      />
      <TextField
        id={`${idPrefix}-descripcion`}
        label="Descripción"
        maxLength={2000}
        containerClassName="md:col-span-2"
        value={valores.descripcion}
        onChange={(event) => onChange({ descripcion: event.target.value })}
      />
      <div className="flex items-center gap-6">
        <div className="flex items-center gap-2">
          <Switch
            id={`${idPrefix}-aplica-iva`}
            checked={valores.aplicaIva}
            onCheckedChange={(checked) => onChange({ aplicaIva: checked })}
          />
          <Label htmlFor={`${idPrefix}-aplica-iva`}>Aplica IVA</Label>
        </div>
        <div className="flex items-center gap-2">
          <Switch
            id={`${idPrefix}-activo`}
            checked={valores.activo}
            onCheckedChange={(checked) => onChange({ activo: checked })}
          />
          <Label htmlFor={`${idPrefix}-activo`}>Activo</Label>
        </div>
      </div>
    </div>
  );
}
