"use client";

import { useEffect, useRef, useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { SimpleSelect } from "@/shared/components/simple-select";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Label } from "@/shared/components/ui/label";
import { Skeleton } from "@/shared/components/ui/skeleton";
import { useEmisoresNoRegistrados, useGruposProveedorOpciones, useRegistrarProveedores } from "../hooks/use-registro-proveedores";
import { aRegistroProveedor, borradorDesdeEmisor, errorBorrador, type ProveedorBorrador } from "../forms/proveedor-borrador";
import { ProveedorBorradorFields } from "../forms/proveedor-borrador-fields";
import { mensajeError } from "../errors";

export interface ProveedoresBatchModalProps {
  open: boolean;
  onClose: () => void;
  /** Se llama tras registrar al menos un proveedor (el listado se refresca). */
  onRegistrado?: () => void;
}

/** Registro en lote de los RUC emisores no registrados. Resultado por fila; las correctas salen de la lista. */
export function ProveedoresBatchModal({ open, onClose, onRegistrado }: Readonly<ProveedoresBatchModalProps>) {
  const emisores = useEmisoresNoRegistrados(open);

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) onClose();
      }}
      title="Registrar proveedores"
      description="Cada RUC emisor no registrado se guarda como proveedor. Las filas con error se quedan para corregir."
      size="xl"
    >
      {emisores.isPending ? (
        <div className="flex flex-col gap-3" aria-busy="true">
          <Skeleton className="h-40 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      ) : null}
      {emisores.isError ? (
        <Alert variant="destructive" role="alert">
          <AlertDescription>No se pudieron cargar los proveedores pendientes.</AlertDescription>
        </Alert>
      ) : null}
      {emisores.data ? <ProveedoresBatchForm emisores={emisores.data} onClose={onClose} onRegistrado={onRegistrado} /> : null}
    </AppModal>
  );
}

interface ProveedoresBatchFormProps {
  emisores: { identificacion: string; razonSocial: string; direccion: string | null }[];
  onClose: () => void;
  onRegistrado?: () => void;
}

function ProveedoresBatchForm({ emisores, onClose, onRegistrado }: Readonly<ProveedoresBatchFormProps>) {
  const registrar = useRegistrarProveedores();
  const grupos = useGruposProveedorOpciones();
  const [filas, setFilas] = useState<ProveedorBorrador[]>(() => emisores.map(borradorDesdeEmisor));
  const [grupoGeneral, setGrupoGeneral] = useState<number | null>(null);
  const [errorFormulario, setErrorFormulario] = useState<string | null>(null);
  const grupoAutoAplicado = useRef(false);
  const gruposData = grupos.data;

  // Con un único grupo de proveedor, se preselecciona en todas las filas si ninguna tiene grupo aún.
  useEffect(() => {
    if (gruposData === undefined || gruposData.length !== 1 || grupoAutoAplicado.current) return;
    grupoAutoAplicado.current = true;
    const unicoGrupo = gruposData[0].id;
    setFilas((actuales) =>
      actuales.some((fila) => fila.grupoId !== null) ? actuales : actuales.map((fila) => ({ ...fila, grupoId: unicoGrupo })),
    );
  }, [gruposData]);

  function cambiar(key: string, cambio: Partial<ProveedorBorrador>) {
    setFilas((actuales) => actuales.map((fila) => (fila.key === key ? { ...fila, ...cambio, error: null } : fila)));
  }

  function aplicarGrupoATodos() {
    if (grupoGeneral === null) return;
    setFilas((actuales) => actuales.map((fila) => (fila.incluido ? { ...fila, grupoId: grupoGeneral, error: null } : fila)));
  }

  function enviar() {
    setErrorFormulario(null);
    const conErrores = filas.map((fila) => (fila.incluido ? { ...fila, error: errorBorrador(fila) } : fila));
    setFilas(conErrores);
    const seleccionadas = conErrores.filter((fila) => fila.incluido);
    if (seleccionadas.length === 0) {
      setErrorFormulario("Selecciona al menos un proveedor");
      return;
    }
    if (seleccionadas.some((fila) => fila.error !== null)) return;

    registrar.mutate(seleccionadas.map(aRegistroProveedor), {
      onSuccess: (resultados) => {
        const okClaves = new Set(resultados.filter((row) => row.ok).map((row) => row.clave));
        const fallidas = new Map(resultados.filter((row) => !row.ok).map((row) => [row.clave, row.motivo ?? "No se pudo registrar"]));
        const restantes = filas.filter((fila) => !okClaves.has(fila.identificacion));
        setFilas(restantes.map((fila) => ({ ...fila, error: fallidas.get(fila.identificacion) ?? null })));
        if (okClaves.size > 0) onRegistrado?.();
        if (restantes.length === 0) onClose();
      },
    });
  }

  if (filas.length === 0) {
    return (
      <Alert role="status">
        <AlertDescription>No hay proveedores pendientes de registrar.</AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-border p-4">
        <div className="flex min-w-64 flex-1 flex-col gap-2">
          <Label htmlFor="proveedores-grupo-general" className="text-sm font-medium">
            Grupo para todos
          </Label>
          <SimpleSelect<number>
            id="proveedores-grupo-general"
            options={grupos.opciones}
            value={grupoGeneral}
            placeholder="Sin grupo"
            clearable
            onChange={(siguiente) => setGrupoGeneral(siguiente)}
          />
        </div>
        <AppButton type="button" variant="outline" disabled={grupoGeneral === null} onClick={aplicarGrupoATodos}>
          Aplicar a todos
        </AppButton>
      </div>

      {filas.map((fila) => (
        <div key={fila.key} className="rounded-xl border border-border p-4">
          <ProveedorBorradorFields
            borrador={fila}
            idPrefix={`proveedor-${fila.key}`}
            seleccionable
            grupoOpciones={grupos.opciones}
            onChange={(cambio) => cambiar(fila.key, cambio)}
          />
        </div>
      ))}

      {errorFormulario !== null ? <p className="text-xs text-destructive">{errorFormulario}</p> : null}
      {registrar.isError ? <p className="text-xs text-destructive">{mensajeError(registrar.error)}</p> : null}
      <div className="flex justify-end gap-2">
        <AppButton type="button" variant="outline" onClick={onClose} disabled={registrar.isPending}>
          Cancelar
        </AppButton>
        <AppButton type="button" loading={registrar.isPending} onClick={enviar}>
          Registrar proveedores
        </AppButton>
      </div>
    </div>
  );
}
