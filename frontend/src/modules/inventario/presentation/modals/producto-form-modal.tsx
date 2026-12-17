"use client";

import { useEffect, useMemo } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle } from "lucide-react";
import { z } from "zod";
import {
  TIPOS_IMPUESTO,
  formatoPrecio,
  precioVentaFinal,
  type Bodega,
  type CategoriaProducto,
  type Producto,
  type TipoImpuesto,
} from "@/modules/inventario/domain/entities";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { NumberField } from "@/shared/components/number-field";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Label } from "@/shared/components/ui/label";
import { Switch } from "@/shared/components/ui/switch";

const FORMULARIO_ID = "producto-form";

const schema = z.object({
  codigo: z.string().trim().min(1, "El código es obligatorio").max(20, "Máximo 20 caracteres"),
  codigo_barras: z.string().max(64).refine((valor) => !valor || /^[A-Za-z0-9_-]+$/.test(valor), "El código de barras debe ser alfanumérico"),
  nombre: z.string().trim().min(2, "El nombre es obligatorio").max(255),
  descripcion: z.string().max(500),
  categoria_id: z.number({ invalid_type_error: "Selecciona una categoría" }).min(1, "Selecciona una categoría"),
  precio_base: z.coerce.number({ invalid_type_error: "El precio de venta es obligatorio" }).gt(0, "El precio debe ser mayor a 0"),
  incluye_iva: z.boolean(),
  aplica_iva: z.boolean(),
  tipo_impuesto: z.string().min(1, "El tipo de impuesto es obligatorio"),
  stock_minimo: z.coerce.number().min(0).default(0),
  stock_maximo: z.preprocess((valor) => (valor === "" || valor === null ? undefined : valor), z.coerce.number().min(0).optional()),
  unidad_medida: z.string().max(20),
  peso: z.preprocess((valor) => (valor === "" || valor === null ? undefined : valor), z.coerce.number().min(0).optional()),
  activo: z.boolean(),
  aplica_inventario: z.boolean(),
  registrar_stock: z.boolean(),
  bodega_id: z.number().nullable(),
  cantidad_inicial: z.coerce.number().min(0).optional(),
}).superRefine((values, ctx) => {
  if (values.aplica_inventario && values.registrar_stock) {
    if (!values.bodega_id) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: "Selecciona una bodega", path: ["bodega_id"] });
    }
    if (!values.cantidad_inicial || values.cantidad_inicial <= 0) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: "La cantidad inicial debe ser mayor a 0", path: ["cantidad_inicial"] });
    }
  }
});

export type ProductoFormValues = z.output<typeof schema>;
type ProductoFormInput = z.input<typeof schema>;

interface Props {
  abierto: boolean;
  cargando?: boolean;
  producto?: Producto | null;
  categorias: CategoriaProducto[];
  bodegas: Bodega[];
  onClose: () => void;
  onSubmit: (values: ProductoFormValues) => Promise<void>;
}

/** Modal de PRODUCTO para crear y editar. El guardado lo resuelve la página (onSubmit). */
export function ProductoFormModal({ abierto, cargando, producto, categorias, bodegas, onClose, onSubmit }: Props) {
  const form = useForm<ProductoFormInput, unknown, ProductoFormValues>({
    resolver: zodResolver(schema),
    defaultValues: valoresIniciales(producto),
  });
  const incluyeIva = form.watch("incluye_iva");
  const aplicaIva = form.watch("aplica_iva");
  const tipoImpuesto = form.watch("tipo_impuesto") as TipoImpuesto;
  const precioBase = Number(form.watch("precio_base") || 0);
  const registrarStock = form.watch("registrar_stock");
  const aplicaInventario = form.watch("aplica_inventario");
  const precioFinal = useMemo(
    () => precioVentaFinal(precioBase || 0, incluyeIva, tipoImpuesto || "15", aplicaIva),
    [aplicaIva, incluyeIva, precioBase, tipoImpuesto],
  );

  useEffect(() => {
    if (abierto) {
      form.reset(valoresIniciales(producto));
    }
  }, [abierto, producto, form]);

  const errores = form.formState.errors;
  const categoriasVisibles = categorias
    .filter((item) => item.activo || item.id === producto?.categoriaId)
    .map((item) => ({ value: item.id, label: item.nombre }));
  const bodegasVisibles = bodegas
    .filter((item) => item.activo)
    .map((item) => ({ value: item.id, label: item.nombre }));

  return (
    <AppModal
      open={abierto}
      onOpenChange={(abriendo) => {
        if (!abriendo) onClose();
      }}
      size="xl"
      title={producto ? "Editar producto" : "Nuevo producto"}
      description="Código, nombre, precio, impuesto y categoría son obligatorios."
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onClose}>Cancelar</AppButton>
          <AppButton
            type="submit"
            form={FORMULARIO_ID}
            loading={cargando}
            disabled={categorias.length === 0}
            className="ml-auto"
          >
            Guardar
          </AppButton>
        </>
      }
    >
      <form id={FORMULARIO_ID} className="space-y-8" onSubmit={form.handleSubmit(onSubmit)}>
        {form.formState.isSubmitted && Object.keys(errores).length > 0 && (
          <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
            <p className="flex items-center gap-2 font-medium"><AlertCircle className="h-4 w-4" aria-hidden="true" /> Revisa los campos</p>
            <ul className="mt-2 list-disc pl-6">
              {Object.values(errores).map((error) => (
                <li key={error.message}>{error.message}</li>
              ))}
            </ul>
          </div>
        )}
        {categorias.length === 0 && (
          <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm">
            Primero crea una categoría en la pestaña Categorías.
          </div>
        )}

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Identificación</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField id="producto-codigo" label="Código" required maxLength={20} error={errores.codigo?.message} {...form.register("codigo")} />
            <TextField
              id="producto-codigo-barras"
              label="Código de barras"
              maxLength={64}
              error={errores.codigo_barras?.message}
              {...form.register("codigo_barras")}
            />
            <TextField
              id="producto-nombre"
              label="Nombre del producto"
              required
              maxLength={255}
              containerClassName="sm:col-span-2"
              error={errores.nombre?.message}
              {...form.register("nombre")}
            />
            <FormField label="Categoría" htmlFor="producto-categoria" required error={errores.categoria_id?.message} className="sm:col-span-2">
              <Controller
                control={form.control}
                name="categoria_id"
                render={({ field }) => (
                  <SimpleSelect
                    id="producto-categoria"
                    options={categoriasVisibles}
                    value={field.value || null}
                    onChange={(valor) => field.onChange(valor ?? 0)}
                    placeholder="Selecciona una categoría"
                    ariaInvalid={Boolean(errores.categoria_id)}
                  />
                )}
              />
            </FormField>
            <TextareaField
              id="producto-descripcion"
              label="Descripción"
              maxLength={500}
              containerClassName="sm:col-span-2"
              error={errores.descripcion?.message}
              {...form.register("descripcion")}
            />
          </div>
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Precio e impuesto</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Precio" htmlFor="producto-precio" required error={errores.precio_base?.message}>
              <Controller
                control={form.control}
                name="precio_base"
                render={({ field }) => (
                  <MoneyInput
                    id="producto-precio"
                    value={field.value === undefined || field.value === null ? "" : String(field.value)}
                    onChange={(valor) => field.onChange(valor)}
                    onBlur={field.onBlur}
                    ariaInvalid={Boolean(errores.precio_base)}
                  />
                )}
              />
            </FormField>
            <FormField label="Tipo de impuesto" htmlFor="producto-impuesto" required error={errores.tipo_impuesto?.message}>
              <Controller
                control={form.control}
                name="tipo_impuesto"
                render={({ field }) => (
                  <SimpleSelect
                    id="producto-impuesto"
                    options={TIPOS_IMPUESTO.map((item) => ({ value: item.value, label: item.label }))}
                    value={field.value || null}
                    onChange={(valor) => field.onChange(valor ?? "")}
                    placeholder="Selecciona"
                    ariaInvalid={Boolean(errores.tipo_impuesto)}
                  />
                )}
              />
            </FormField>
          </div>
          <Controller
            control={form.control}
            name="aplica_iva"
            render={({ field }) => (
              <CasillaTexto id="producto-aplica-iva" checked={field.value} onChange={field.onChange} texto="Aplica IVA" />
            )}
          />
          <Controller
            control={form.control}
            name="incluye_iva"
            render={({ field }) => (
              <CasillaTexto id="producto-incluye-iva" checked={field.value} onChange={field.onChange} texto="El precio ya incluye IVA" />
            )}
          />
          <p className="text-sm text-muted-foreground">
            Precio de venta que se guardará: <strong className="text-foreground">{formatoPrecio(precioFinal || 0)}</strong>
          </p>
        </section>

        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-primary">Inventario</h3>
          <Controller
            control={form.control}
            name="aplica_inventario"
            render={({ field }) => (
              <CasillaTexto id="producto-aplica-inventario" checked={field.value} onChange={field.onChange} texto="Aplica inventario" />
            )}
          />
          {!aplicaInventario && (
            <p className="text-sm text-muted-foreground">Este producto no moverá stock ni generará errores de inventario.</p>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <NumberField id="producto-stock-minimo" label="Stock mínimo" min="0" step="0.01" error={errores.stock_minimo?.message} {...form.register("stock_minimo")} />
            <NumberField id="producto-stock-maximo" label="Stock máximo" min="0" step="0.01" error={errores.stock_maximo?.message} {...form.register("stock_maximo")} />
            <TextField id="producto-unidad" label="Unidad de medida" maxLength={20} error={errores.unidad_medida?.message} {...form.register("unidad_medida")} />
            <NumberField id="producto-peso" label="Peso" min="0" step="0.01" error={errores.peso?.message} {...form.register("peso")} />
          </div>
          <Controller
            control={form.control}
            name="activo"
            render={({ field }) => (
              <div className="flex items-center gap-2">
                <Switch id="producto-activo" checked={field.value} onCheckedChange={(valor) => field.onChange(valor)} />
                <Label htmlFor="producto-activo">Producto activo</Label>
              </div>
            )}
          />
        </section>

        {!producto && aplicaInventario && (
          <section className="space-y-4 rounded-lg border border-border p-4">
            <Controller
              control={form.control}
              name="registrar_stock"
              render={({ field }) => (
                <CasillaTexto id="producto-registrar-stock" checked={field.value} onChange={field.onChange} texto="Registrar inventario inicial" />
              )}
            />
            {registrarStock && (
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Bodega" htmlFor="producto-bodega" required error={errores.bodega_id?.message}>
                  <Controller
                    control={form.control}
                    name="bodega_id"
                    render={({ field }) => (
                      <SimpleSelect
                        id="producto-bodega"
                        options={bodegasVisibles}
                        value={field.value ?? null}
                        onChange={(valor) => field.onChange(valor)}
                        placeholder="Selecciona una bodega"
                        ariaInvalid={Boolean(errores.bodega_id)}
                      />
                    )}
                  />
                </FormField>
                <NumberField
                  id="producto-cantidad-inicial"
                  label="Cantidad inicial"
                  required
                  min="0.01"
                  step="0.01"
                  error={errores.cantidad_inicial?.message}
                  {...form.register("cantidad_inicial")}
                />
              </div>
            )}
          </section>
        )}
      </form>
    </AppModal>
  );
}

interface CasillaTextoProps {
  id: string;
  checked: boolean;
  onChange: (valor: boolean) => void;
  texto: string;
}

/** Casilla con etiqueta, usada para las banderas de IVA e inventario. */
function CasillaTexto({ id, checked, onChange, texto }: Readonly<CasillaTextoProps>) {
  return (
    <div className="flex items-center gap-2">
      <Checkbox id={id} checked={checked} onCheckedChange={(valor) => onChange(valor)} />
      <Label htmlFor={id}>{texto}</Label>
    </div>
  );
}

function valoresIniciales(producto?: Producto | null): ProductoFormInput {
  return {
    codigo: producto?.codigo ?? "",
    codigo_barras: producto?.codigoBarras ?? "",
    nombre: producto?.nombre ?? "",
    descripcion: producto?.descripcion ?? "",
    categoria_id: producto?.categoriaId ?? ("" as unknown as number),
    precio_base: producto?.precioVenta ?? ("" as unknown as number),
    incluye_iva: true,
    aplica_iva: producto?.aplicaIva ?? true,
    tipo_impuesto: producto?.tipoImpuesto ?? "",
    stock_minimo: producto?.stockMinimo ?? 0,
    stock_maximo: producto?.stockMaximo ?? undefined,
    unidad_medida: producto?.unidadMedida ?? "UN",
    peso: producto?.peso ?? undefined,
    activo: producto?.activo ?? true,
    aplica_inventario: producto?.aplicaInventario ?? true,
    registrar_stock: false,
    bodega_id: null,
    cantidad_inicial: undefined,
  };
}
