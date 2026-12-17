"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { SectionCard } from "@/shared/components/section-card";
import { PackageIcon } from "lucide-react";
import { calcularRetencion, tipoRetencionKind } from "../../domain/retentions";
import { calcularTotalesCompra, type EntradaLineaCompra } from "../../domain/calculations";
import { numeroDeTexto } from "../forms/form-values";
import type { CompraInput, DetalleCompra, ProveedorOpcion, VistaPreviaCompra } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import { mensajeErrorCompra, useDefaultsProveedorCompra } from "../hooks/use-compras";
import { CompraHeaderFields } from "../forms/compra-header-fields";
import { CompraLinesFields } from "../forms/compra-lines-fields";
import {
  aEntrada,
  compraFormEsquema,
  filaRetencionDesdeTipo,
  valoresIniciales,
  type CompraFormValues,
} from "../forms/form-values";
import { CompraRetencionesSection } from "../sections/compra-retenciones-section";
import { CompraSummary } from "../sections/compra-summary";

const FORM_ID = "formulario-compra";
const TIEMPO_DEBOUNCE_MS = 400;

export interface CompraFormModalProps {
  /** Borrador a editar. Null = compra nueva. */
  detalle: DetalleCompra | null;
  guardando: boolean;
  onClose: () => void;
  onGuardar: (input: CompraInput) => void;
}

/**
 * Modal de nueva compra y edición de borrador con el diseño de disar. Al elegir proveedor precarga su
 * dirección y sus retenciones (solo si la empresa es agente). Las retenciones van en el payload solo si es agente.
 */
export function CompraFormModal({ detalle, guardando, onClose, onGuardar }: Readonly<CompraFormModalProps>) {
  const esEdicion = detalle !== null;
  const form = useForm<CompraFormValues>({
    resolver: zodResolver(compraFormEsquema),
    defaultValues: valoresIniciales(detalle),
  });
  const { control, setValue, handleSubmit } = form;

  const proveedorId = useWatch({ control, name: "proveedorId" });
  const defaults = useDefaultsProveedorCompra(proveedorId);
  const esAgente = defaults.data?.esAgenteRetencion ?? false;
  const cargandoDefaults = proveedorId !== null && defaults.isPending;
  const direccion = proveedorId !== null ? (defaults.data?.direccion ?? "") : "";

  const catalogoTiposCredito = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "tipos-credito"], queryFn: () => comprasApi.listarTiposCredito() });
  const catalogoSustentos = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "sustentos"], queryFn: () => comprasApi.listarSustentos() });
  const catalogoBodegas = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "bodegas"], queryFn: () => comprasApi.listarBodegas() });
  const catalogoFormasPago = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "formas-pago"], queryFn: () => comprasApi.listarFormasPago() });
  const catalogoRetenciones = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "tipos-retencion"], queryFn: () => comprasApi.listarTiposRetencion() });

  // Precarga: tras elegir proveedor se espera su respuesta fresca (posterior a la elección) y se marcan sus retenciones.
  const [precarga, setPrecarga] = useState<{ proveedorId: number; elegidoEn: number } | null>(null);
  useEffect(() => {
    if (precarga === null || precarga.proveedorId !== proveedorId) return;
    if (defaults.isError) {
      setPrecarga(null);
      return;
    }
    if (!defaults.data || defaults.isFetching || defaults.dataUpdatedAt < precarga.elegidoEn) return;
    setPrecarga(null);
    const tipos = defaults.data.esAgenteRetencion ? defaults.data.tiposRetencion : [];
    setValue(
      "retenciones",
      tipos.map((tipo) => filaRetencionDesdeTipo(tipo, true)),
      { shouldDirty: true },
    );
  }, [precarga, proveedorId, defaults.data, defaults.isError, defaults.isFetching, defaults.dataUpdatedAt, setValue]);

  function alElegirProveedor(proveedor: ProveedorOpcion) {
    setValue("retenciones", [], { shouldDirty: true });
    setPrecarga({ proveedorId: proveedor.id, elegidoEn: Date.now() });
    // Mismo proveedor: la clave de consulta no cambia, así que se pide la respuesta de nuevo.
    if (proveedor.id === proveedorId) void defaults.refetch();
  }

  // Vista previa del backend en vivo: solo con datos válidos, con debounce para no pedir en cada tecla.
  const valores = useWatch({ control });
  const claveEntrada = useMemo(() => {
    const resultado = compraFormEsquema.safeParse(valores);
    return resultado.success ? JSON.stringify(aEntrada(resultado.data, esAgente)) : null;
  }, [valores, esAgente]);
  const [claveDiferida, setClaveDiferida] = useState<string | null>(null);
  useEffect(() => {
    const temporizador = setTimeout(() => setClaveDiferida(claveEntrada), TIEMPO_DEBOUNCE_MS);
    return () => clearTimeout(temporizador);
  }, [claveEntrada]);

  const previa = useQuery({
    queryKey: [COMPRAS_KEY, "vista-previa", claveDiferida],
    queryFn: (): Promise<VistaPreviaCompra> => {
      if (claveDiferida === null) throw new Error("SIN DATOS PARA LA VISTA PREVIA");
      return comprasApi.vistaPrevia(JSON.parse(claveDiferida) as CompraInput);
    },
    enabled: claveDiferida !== null,
    retry: false,
  });

  // Totales en vivo (como disar): se calculan en el frontend a partir de las líneas y retenciones.
  const itemsVivos = useWatch({ control, name: "items" });
  const retencionesVivas = useWatch({ control, name: "retenciones" });
  const entradasLineas: EntradaLineaCompra[] = (itemsVivos ?? []).map((item) => ({
    cantidad: numeroDeTexto(item.cantidad) ?? 0,
    precioUnitario: numeroDeTexto(item.precioUnitario) ?? 0,
    descuentoPorcentaje: numeroDeTexto(item.descuentoPorcentaje) ?? 0,
    tipoImpuesto: item.tipoImpuesto,
  }));
  const totales = calcularTotalesCompra(entradasLineas);
  const bases = { subtotalSinImpuestos: totales.subtotalSinImpuestos, ivaTotal: totales.ivaTotal };
  const totalRetenido = (retencionesVivas ?? [])
    .filter((fila) => fila.aplica)
    .reduce((suma, fila) => suma + calcularRetencion(tipoRetencionKind(fila.tipo), fila.porcentaje, bases).valor, 0);

  const enviar = handleSubmit((datos) => onGuardar(aEntrada(datos, esAgente)));

  return (
    <AppModal
      open
      onOpenChange={(abierto) => {
        if (!abierto && !guardando) onClose();
      }}
      title={esEdicion ? "Editar borrador de compra" : "Nueva compra"}
      description={esEdicion ? undefined : "Registra la factura del proveedor como borrador."}
      size="xl"
      footer={
        <>
          <AppButton variant="outline" onClick={onClose} disabled={guardando}>
            Cancelar
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={guardando} disabled={guardando || cargandoDefaults}>
            Guardar borrador
          </AppButton>
        </>
      }
    >
      <form id={FORM_ID} noValidate className="flex flex-col gap-4" onSubmit={enviar}>
        {previa.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {mensajeErrorCompra(previa.error)}
          </p>
        ) : null}

        <CompraHeaderFields
          form={form}
          direccionProveedor={direccion}
          tiposCredito={catalogoTiposCredito.data ?? []}
          sustentos={catalogoSustentos.data ?? []}
          bodegas={catalogoBodegas.data ?? []}
          formasPago={catalogoFormasPago.data ?? []}
          onProveedorElegido={alElegirProveedor}
        />

        <SectionCard dense title="Detalle de ítems" icon={PackageIcon} required>
          <CompraLinesFields form={form} proveedorId={proveedorId} bodegas={catalogoBodegas.data ?? []} />
        </SectionCard>

        {esAgente ? (
          <CompraRetencionesSection
            form={form}
            tiposRetencion={catalogoRetenciones.data ?? []}
            bases={bases}
          />
        ) : null}

        <CompraSummary totales={totales} totalRetenido={totalRetenido} cronograma={previa.data?.cronograma ?? []} />
      </form>
    </AppModal>
  );
}
