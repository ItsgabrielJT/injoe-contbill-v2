"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { SimpleSelect } from "@/shared/components/simple-select";
import { Switch } from "@/shared/components/ui/switch";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import type { DetalleCompra, DetallesCompraInput } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import { aFormatoOracion } from "@/shared/lib/formato";

const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;

interface EditarDetallesModalProps {
  abierto: boolean;
  onCerrar: () => void;
  detalle: DetalleCompra;
  guardando: boolean;
  /** Mensaje del backend (p. ej. 409 por pagos aplicados). */
  error: string | null;
  onConfirmar: (datos: DetallesCompraInput) => void;
}

const FORM_ID = "formulario-editar-detalles";

/** Modal EDITAR DETALLES de una compra procesada: notas, autorización, sustento y retenciones (PATCH /detalles). */
export function EditarDetallesModal({ abierto, onCerrar, detalle, guardando, error, onConfirmar }: Readonly<EditarDetallesModalProps>) {
  const [notas, setNotas] = useState(detalle.notas ?? "");
  const [numeroAutorizacion, setNumeroAutorizacion] = useState(detalle.numeroAutorizacion ?? "");
  const [fechaAutorizacion, setFechaAutorizacion] = useState(detalle.fechaAutorizacionSri?.slice(0, 10) ?? "");
  const [sustentoId, setSustentoId] = useState<number | null>(detalle.sustento?.id ?? null);
  const [retencionesIds, setRetencionesIds] = useState<number[]>(detalle.retenciones.map((ret) => ret.tipoRetencionId));
  const [errorLocal, setErrorLocal] = useState<string | null>(null);

  const catalogoSustentos = useQuery({
    queryKey: [COMPRAS_KEY, "catalogo", "sustentos"],
    queryFn: () => comprasApi.listarSustentos(),
    enabled: abierto,
  });
  const catalogoRetenciones = useQuery({
    queryKey: [COMPRAS_KEY, "catalogo", "tipos-retencion"],
    queryFn: () => comprasApi.listarTiposRetencion(),
    enabled: abierto,
  });

  function enviar() {
    setErrorLocal(null);
    if (fechaAutorizacion !== "" && !PATRON_FECHA.test(fechaAutorizacion)) {
      setErrorLocal("Fecha de autorización no válida");
      return;
    }
    onConfirmar({
      notas: notas.trim() === "" ? null : notas.trim().toUpperCase(),
      numeroAutorizacion: numeroAutorizacion.trim() === "" ? null : numeroAutorizacion.trim().toUpperCase(),
      fechaAutorizacionSri: fechaAutorizacion === "" ? null : fechaAutorizacion,
      sustentoTributarioId: sustentoId,
      retencionesIds,
    });
  }

  const mensaje = errorLocal ?? error;

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={`Editar detalles ${detalle.numeroDocumento}`}
      description="Solo se cambian notas, autorización, sustento y retenciones."
      size="lg"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            Cancelar
          </AppButton>
          <AppButton type="submit" form={FORM_ID} loading={guardando}>
            Guardar
          </AppButton>
        </>
      }
    >
      <form
        id={FORM_ID}
        noValidate
        className="flex flex-col gap-4"
        onSubmit={(evento) => {
          evento.preventDefault();
          enviar();
        }}
      >
        {mensaje ? (
          <InfoPanel title="No se pudo guardar" tone="warning">
            {mensaje}
          </InfoPanel>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField id="detalle-autorizacion" label="Núm. autorización" uppercase maxLength={60} value={numeroAutorizacion} onChange={(e) => setNumeroAutorizacion(e.target.value)} />
          <label htmlFor="detalle-fecha" className="grid gap-1.5 text-sm font-medium">
            Fecha de autorización SRI
            <input id="detalle-fecha" type="date" value={fechaAutorizacion} onChange={(e) => setFechaAutorizacion(e.target.value)} className="h-10 rounded-md border border-input bg-background px-3 text-sm font-normal" />
          </label>
          <div className="grid gap-1.5 text-sm font-medium">
            Tipo de compra (Sustento)
            <SimpleSelect
              id="detalle-sustento"
              options={(catalogoSustentos.data ?? []).map((item) => ({ value: item.id, label: item.nombre }))}
              value={sustentoId}
              placeholder="Seleccione"
              clearable
              onChange={setSustentoId}
            />
          </div>
          <div className="sm:col-span-2">
            <TextareaField id="detalle-notas" label="Notas" uppercase rows={3} maxLength={1000} value={notas} onChange={(e) => setNotas(e.target.value)} />
          </div>
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-sm font-medium">Retenciones</span>
          {(catalogoRetenciones.data ?? []).map((tipo) => (
            <div key={tipo.id} className="flex items-center gap-3">
              <Switch
                id={`detalle-retencion-${tipo.id}`}
                checked={retencionesIds.includes(tipo.id)}
                onCheckedChange={(activo) =>
                  setRetencionesIds((actual) => (activo ? [...actual, tipo.id] : actual.filter((id) => id !== tipo.id)))
                }
              />
              <span className="text-sm">{`${tipo.tipo} · ${tipo.codigoSri} · ${tipo.porcentaje}% · ${aFormatoOracion(tipo.nombre)}`}</span>
            </div>
          ))}
        </div>
      </form>
    </AppModal>
  );
}
