"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { AsyncSelect } from "@/shared/components/async-select";
import { SimpleSelect, type SimpleSelectOption } from "@/shared/components/simple-select";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import type {
  ComprobanteItem,
  FilaLoteHomologacion,
  HomologacionInput,
  ModoHomologacion,
  ProductoOpcion,
  ServicioOpcion,
} from "../../domain/entities";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { MAX_FILAS_LOTE_HOMOLOGACION } from "../../domain/labels";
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

const MODO_APLICAR_OPCIONES: SimpleSelectOption<"producto_existente" | "servicio">[] = [
  { value: "producto_existente", label: "Producto existente" },
  { value: "servicio", label: "Servicio" },
];

interface FilaLote {
  item: ComprobanteItem;
  modo: ModoHomologacion;
  producto: ProductoOpcion | null;
  servicio: ServicioOpcion | null;
  valores: ProductoNuevoValores;
  error: string | null;
}

function filaInicial(item: ComprobanteItem): FilaLote {
  return {
    item,
    modo: "producto_nuevo",
    producto: null,
    servicio: null,
    valores: valoresProductoDesdeItem(item),
    error: null,
  };
}

/** Homologación de una fila: la elección completa o el mensaje de error de campo. */
function homologacionDeFila(fila: FilaLote): HomologacionInput | string {
  if (fila.modo === "producto_nuevo") {
    const fallo = errorProductoNuevo(fila.valores);
    if (fallo !== null) return fallo;
    return { modo: "producto_nuevo", producto: aProductoNuevoInput(fila.valores) };
  }
  if (fila.modo === "producto_existente") {
    return fila.producto === null ? "Selecciona un producto" : { modo: "producto_existente", productoId: fila.producto.id };
  }
  return fila.servicio === null ? "Selecciona un servicio" : { modo: "servicio", servicioId: fila.servicio.id };
}

export interface HomologarBatchModalProps {
  open: boolean;
  comprobanteId: number;
  items: ComprobanteItem[];
  onClose: () => void;
  onDone?: () => void;
}

/** Homologación masiva: una fila por ítem, "Aplicar a todos" y confirmación todo o nada. */
export function HomologarBatchModal({ open, comprobanteId, items, onClose, onDone }: Readonly<HomologarBatchModalProps>) {
  const { lote } = useHomologacion();
  const categorias = useCategoriasOpciones();
  const [filas, setFilas] = useState<FilaLote[]>(() => items.map(filaInicial));
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [aplicarModo, setAplicarModo] = useState<"producto_existente" | "servicio">("producto_existente");
  const [aplicarProducto, setAplicarProducto] = useState<ProductoOpcion | null>(null);
  const [aplicarServicio, setAplicarServicio] = useState<ServicioOpcion | null>(null);

  const aplicarListo = aplicarModo === "producto_existente" ? aplicarProducto !== null : aplicarServicio !== null;
  const excedeLimite = filas.length > MAX_FILAS_LOTE_HOMOLOGACION;

  function actualizarFila(indice: number, cambio: Partial<FilaLote>) {
    setFilas((actuales) => actuales.map((fila, i) => (i === indice ? { ...fila, ...cambio, error: null } : fila)));
  }

  function aplicarATodos() {
    setFilas((actuales) =>
      actuales.map((fila) => {
        if (aplicarModo === "producto_existente" && aplicarProducto) {
          return { ...fila, modo: "producto_existente", producto: aplicarProducto, error: null };
        }
        if (aplicarModo === "servicio" && aplicarServicio) {
          return { ...fila, modo: "servicio", servicio: aplicarServicio, error: null };
        }
        return fila;
      }),
    );
  }

  function confirmar() {
    setErrorGeneral(null);
    const resultados = filas.map((fila) => homologacionDeFila(fila));
    setFilas((actuales) =>
      actuales.map((fila, i) => {
        const resultado = resultados[i];
        return { ...fila, error: typeof resultado === "string" ? resultado : null };
      }),
    );
    if (resultados.some((resultado) => typeof resultado === "string")) {
      return;
    }
    const payload: FilaLoteHomologacion[] = filas.map((fila, i) => ({
      comprobanteId,
      itemId: fila.item.id,
      homologacion: resultados[i] as HomologacionInput,
    }));
    lote.mutate(payload, {
      onSuccess: () => {
        onDone?.();
        onClose();
      },
      onError: (error) => setErrorGeneral(mensajeError(error)),
    });
  }

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) onClose();
      }}
      title="Homologar seleccionados"
      description="Elige para cada ítem un producto, un servicio o crear un producto. Ninguna fila se guarda si alguna está incompleta."
      size="xl"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onClose} disabled={lote.isPending} className="ml-auto">
            Cancelar
          </AppButton>
          <AppButton type="button" loading={lote.isPending} disabled={excedeLimite} onClick={confirmar}>
            {`Homologar ${filas.length} ítems`}
          </AppButton>
        </>
      }
    >
      <div className="mb-4 flex flex-col gap-3 rounded-xl border border-border bg-muted/40 p-3 md:flex-row md:items-end">
        <div className="flex flex-col gap-2 md:w-56">
          <span className="text-sm font-medium">Aplicar a todos</span>
          <SimpleSelect<"producto_existente" | "servicio">
            options={MODO_APLICAR_OPCIONES}
            value={aplicarModo}
            onChange={(siguiente) => siguiente !== null && setAplicarModo(siguiente)}
          />
        </div>
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          {aplicarModo === "producto_existente" ? (
            <AsyncSelect<ProductoOpcion>
              value={aplicarProducto?.id ?? null}
              selectedLabel={aplicarProducto ? `${aplicarProducto.codigo} · ${aplicarProducto.nombre}` : null}
              onChange={setAplicarProducto}
              fetcher={(texto) => comprobantesApi.buscarProductos(texto)}
              getValue={(fila) => fila.id}
              getLabel={(fila) => `${fila.codigo} · ${fila.nombre}`}
              queryKey={[COMPROBANTES_KEY, "lote-buscar-productos"]}
              placeholder="Buscar producto"
              uppercase
            />
          ) : (
            <AsyncSelect<ServicioOpcion>
              value={aplicarServicio?.id ?? null}
              selectedLabel={aplicarServicio ? `${aplicarServicio.codigo} · ${aplicarServicio.nombre}` : null}
              onChange={setAplicarServicio}
              fetcher={(texto) => comprobantesApi.buscarServicios(texto)}
              getValue={(fila) => fila.id}
              getLabel={(fila) => `${fila.codigo} · ${fila.nombre}`}
              queryKey={[COMPROBANTES_KEY, "lote-buscar-servicios"]}
              placeholder="Buscar servicio"
              uppercase
            />
          )}
        </div>
        <AppButton type="button" variant="secondary" disabled={!aplicarListo} onClick={aplicarATodos}>
          Aplicar a todos
        </AppButton>
      </div>

      <div className="flex flex-col gap-3">
        {filas.map((fila, indice) => (
          <div
            key={fila.item.id}
            className={`flex flex-col gap-3 rounded-xl border p-3 ${fila.error ? "border-destructive/50" : "border-border"}`}
          >
            <div className="flex flex-col gap-1">
              <span className="text-sm font-medium uppercase">{fila.item.descripcion}</span>
              <span className="text-xs text-muted-foreground">
                Código <span className="uppercase">{fila.item.codigoPrincipal ?? "—"}</span> · Cantidad {fila.item.cantidad}
              </span>
            </div>
            <SimpleSelect<ModoHomologacion>
              id={`lote-modo-${indice}`}
              options={MODO_OPCIONES}
              value={fila.modo}
              ariaInvalid={fila.error !== null}
              onChange={(siguiente) => siguiente !== null && actualizarFila(indice, { modo: siguiente })}
            />

            {fila.modo === "producto_existente" ? (
              <AsyncSelect<ProductoOpcion>
                value={fila.producto?.id ?? null}
                selectedLabel={fila.producto ? `${fila.producto.codigo} · ${fila.producto.nombre}` : null}
                onChange={(producto) => actualizarFila(indice, { producto })}
                fetcher={(texto) => comprobantesApi.buscarProductos(texto)}
                getValue={(producto) => producto.id}
                getLabel={(producto) => `${producto.codigo} · ${producto.nombre}`}
                queryKey={[COMPROBANTES_KEY, "fila-buscar-productos"]}
                placeholder="Buscar producto"
                uppercase
              />
            ) : null}

            {fila.modo === "servicio" ? (
              <AsyncSelect<ServicioOpcion>
                value={fila.servicio?.id ?? null}
                selectedLabel={fila.servicio ? `${fila.servicio.codigo} · ${fila.servicio.nombre}` : null}
                onChange={(servicio) => actualizarFila(indice, { servicio })}
                fetcher={(texto) => comprobantesApi.buscarServicios(texto)}
                getValue={(servicio) => servicio.id}
                getLabel={(servicio) => `${servicio.codigo} · ${servicio.nombre}`}
                queryKey={[COMPROBANTES_KEY, "fila-buscar-servicios"]}
                placeholder="Buscar servicio"
                uppercase
              />
            ) : null}

            {fila.modo === "producto_nuevo" ? (
              <ProductoNuevoFields
                valores={fila.valores}
                idPrefix={`lote-${indice}`}
                categorias={categorias.opciones}
                onChange={(cambio) => actualizarFila(indice, { valores: { ...fila.valores, ...cambio } })}
              />
            ) : null}

            {fila.error ? <p className="text-xs text-destructive">{fila.error}</p> : null}
          </div>
        ))}
      </div>

      {errorGeneral !== null ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{errorGeneral}</AlertDescription>
        </Alert>
      ) : null}
    </AppModal>
  );
}
