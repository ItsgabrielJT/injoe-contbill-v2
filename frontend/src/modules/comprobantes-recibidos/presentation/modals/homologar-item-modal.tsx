"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { AsyncSelect } from "@/shared/components/async-select";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import type { ComprobanteItem, HomologacionInput, ModoHomologacion, ProductoOpcion, ServicioOpcion } from "../../domain/entities";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { aProductoNuevoInput, errorProductoNuevo, valoresProductoDesdeItem, type ProductoNuevoValores } from "../forms/producto-nuevo";
import { ProductoNuevoFields } from "../forms/producto-nuevo-fields";
import { useCategoriasOpciones } from "../hooks/use-catalogos-homologacion";
import { useHomologacion } from "../hooks/use-homologacion";
import { comprobantesApi } from "../../infrastructure/comprobantes-api";
import { mensajeError } from "../errors";

const MODO_OPCIONES: SimpleSelectOption<ModoHomologacion>[] = [
  { value: "producto_nuevo", label: "Crear producto" },
  { value: "producto_existente", label: "Enlazar producto existente" },
  { value: "servicio", label: "Asignar servicio" },
];

const FORMULARIO_ID = "homologar-producto-nuevo";

export interface HomologarItemModalProps {
  open: boolean;
  comprobanteId: number;
  /** Ítem a homologar. El padre lo monta con key por ítem para reiniciar la elección. */
  item: ComprobanteItem;
  onClose: () => void;
}

/** Homologa un ítem: crear producto (categoría obligatoria), enlazar producto existente o asignar servicio. */
export function HomologarItemModal({ open, comprobanteId, item, onClose }: Readonly<HomologarItemModalProps>) {
  const { homologar } = useHomologacion();
  const categorias = useCategoriasOpciones();
  const [modo, setModo] = useState<ModoHomologacion>("producto_nuevo");
  const [producto, setProducto] = useState<ProductoOpcion | null>(null);
  const [servicio, setServicio] = useState<ServicioOpcion | null>(null);
  const [valores, setValores] = useState<ProductoNuevoValores>(() => valoresProductoDesdeItem(item));
  const [errorForm, setErrorForm] = useState<string | null>(null);

  function enviar() {
    setErrorForm(null);
    let homologacion: HomologacionInput;
    if (modo === "producto_nuevo") {
      const fallo = errorProductoNuevo(valores);
      if (fallo !== null) {
        setErrorForm(fallo);
        return;
      }
      homologacion = { modo: "producto_nuevo", producto: aProductoNuevoInput(valores) };
    } else if (modo === "producto_existente") {
      if (producto === null) {
        setErrorForm("Selecciona un producto");
        return;
      }
      homologacion = { modo: "producto_existente", productoId: producto.id };
    } else {
      if (servicio === null) {
        setErrorForm("Selecciona un servicio");
        return;
      }
      homologacion = { modo: "servicio", servicioId: servicio.id };
    }
    homologar.mutate({ comprobanteId, itemId: item.id, homologacion }, { onSuccess: () => onClose() });
  }

  const enviando = homologar.isPending;

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) onClose();
      }}
      title="Homologar ítem"
      description="Elige el producto o servicio con el que se homologa este ítem."
      size="xl"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onClose} disabled={enviando} className="ml-auto">
            Cancelar
          </AppButton>
          {modo === "producto_nuevo" ? (
            <AppButton type="submit" form={FORMULARIO_ID} loading={enviando}>
              Crear y homologar
            </AppButton>
          ) : (
            <AppButton type="button" loading={enviando} onClick={enviar}>
              Homologar
            </AppButton>
          )}
        </>
      }
    >
      <div className="mb-4 flex flex-col gap-1 rounded-xl border border-border bg-muted/40 p-3">
        <span className="text-xs text-muted-foreground">Ítem del comprobante</span>
        <span className="text-sm font-medium uppercase">{item.descripcion}</span>
        <span className="text-xs text-muted-foreground">
          Código <span className="uppercase">{item.codigoPrincipal ?? "—"}</span> · Cantidad {item.cantidad}
        </span>
      </div>

      <form
        id={FORMULARIO_ID}
        className="flex flex-col gap-5"
        onSubmit={(event) => {
          event.preventDefault();
          enviar();
        }}
      >
        <div className="flex flex-col gap-2">
          <span className="text-sm font-medium">Homologar con</span>
          <SimpleSelect<ModoHomologacion>
            id="homologar-modo"
            options={MODO_OPCIONES}
            value={modo}
            onChange={(siguiente) => siguiente !== null && setModo(siguiente)}
          />
        </div>

        {modo === "producto_nuevo" ? (
          <ProductoNuevoFields
            valores={valores}
            idPrefix="homologar-item"
            categorias={categorias.opciones}
            onChange={(cambio) => setValores((actual) => ({ ...actual, ...cambio }))}
          />
        ) : null}

        {modo === "producto_existente" ? (
          <AsyncSelect<ProductoOpcion>
            id="homologar-producto"
            value={producto?.id ?? null}
            selectedLabel={producto ? `${producto.codigo} · ${producto.nombre}` : null}
            onChange={setProducto}
            fetcher={(texto) => comprobantesApi.buscarProductos(texto)}
            getValue={(fila) => fila.id}
            getLabel={(fila) => `${fila.codigo} · ${fila.nombre}`}
            queryKey={[COMPROBANTES_KEY, "buscar-productos"]}
            placeholder="Buscar producto por código o nombre"
            uppercase
          />
        ) : null}

        {modo === "servicio" ? (
          <AsyncSelect<ServicioOpcion>
            id="homologar-servicio"
            value={servicio?.id ?? null}
            selectedLabel={servicio ? `${servicio.codigo} · ${servicio.nombre}` : null}
            onChange={setServicio}
            fetcher={(texto) => comprobantesApi.buscarServicios(texto)}
            getValue={(fila) => fila.id}
            getLabel={(fila) => `${fila.codigo} · ${fila.nombre}`}
            queryKey={[COMPROBANTES_KEY, "buscar-servicios"]}
            placeholder="Buscar servicio por código o nombre"
            uppercase
          />
        ) : null}
      </form>

      {errorForm !== null ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{errorForm}</AlertDescription>
        </Alert>
      ) : null}
      {homologar.isError ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{mensajeError(homologar.error)}</AlertDescription>
        </Alert>
      ) : null}
    </AppModal>
  );
}
