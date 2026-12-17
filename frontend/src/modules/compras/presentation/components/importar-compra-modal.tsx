"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { FormField } from "@/shared/components/form-field";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Input } from "@/shared/components/ui/input";
import type { DetalleCompra, VistaPreviaImportacion } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { comprasApi } from "../../infrastructure/compras-api";
import { mensajeErrorCompra } from "../hooks/use-compras";
import {
  construirConfirmacion,
  crearBorrador,
  validarBorrador,
  type BorradorImportacion,
} from "./importacion-compra-borrador";
import { RevisarImportacionCompra } from "./revisar-importacion-compra";

const TAMANIO_MAXIMO_ARCHIVO = 2 * 1024 * 1024;
const EXTENSIONES_PERMITIDAS = [".xml", ".pdf"];

/** Error de validación del archivo en el cliente (en MAYÚSCULAS) o null si es válido. */
function validarArchivo(archivo: File): string | null {
  const nombre = archivo.name.toLowerCase();
  if (!EXTENSIONES_PERMITIDAS.some((extension) => nombre.endsWith(extension))) {
    return "FORMATO NO PERMITIDO. SUBA UN ARCHIVO .XML O .PDF.";
  }
  if (archivo.size === 0) return "EL ARCHIVO ESTÁ VACÍO.";
  if (archivo.size > TAMANIO_MAXIMO_ARCHIVO) return "EL ARCHIVO SUPERA EL MÁXIMO DE 2 MB.";
  return null;
}

type Paso = "archivo" | "revision";

interface ImportarCompraModalProps {
  onCerrar: () => void;
  /** Se llama con el detalle de la compra creada. */
  onImportada: (compra: DetalleCompra) => void;
}

/** Modal en 2 pasos: subir XML o RIDE y revisar antes de crear la compra. Se monta solo cuando está abierto. */
export function ImportarCompraModal({ onCerrar, onImportada }: ImportarCompraModalProps) {
  const queryClient = useQueryClient();
  const [paso, setPaso] = useState<Paso>("archivo");
  const [archivo, setArchivo] = useState<File | null>(null);
  const [errorArchivo, setErrorArchivo] = useState<string | null>(null);
  const [previa, setPrevia] = useState<VistaPreviaImportacion | null>(null);
  const [borrador, setBorrador] = useState<BorradorImportacion | null>(null);
  const [errorConfirmar, setErrorConfirmar] = useState<string | null>(null);

  const previsualizar = useMutation({
    mutationFn: (archivoSubido: File) => comprasApi.previsualizarImportacion(archivoSubido),
    onSuccess: (vista) => {
      setErrorArchivo(null);
      setPrevia(vista);
      setBorrador(crearBorrador(vista));
      setPaso("revision");
    },
    onError: (error) => setErrorArchivo(mensajeErrorCompra(error)),
  });

  const confirmar = useMutation({
    mutationFn: (datos: Parameters<typeof comprasApi.confirmarImportacion>[0]) => comprasApi.confirmarImportacion(datos),
    onSuccess: (compra) => {
      void queryClient.invalidateQueries({ queryKey: [COMPRAS_KEY] });
      onImportada(compra);
    },
    onError: (error) => setErrorConfirmar(mensajeErrorCompra(error)),
  });

  function siguiente() {
    if (!archivo) return;
    const error = validarArchivo(archivo);
    setErrorArchivo(error);
    if (error) return;
    previsualizar.mutate(archivo);
  }

  function volverAArchivo() {
    setPaso("archivo");
    setPrevia(null);
    setBorrador(null);
    setErrorConfirmar(null);
  }

  function confirmarImportacion() {
    if (!previa || !borrador) return;
    const error = validarBorrador(previa, borrador);
    setErrorConfirmar(error);
    if (error) return;
    confirmar.mutate(construirConfirmacion(previa, borrador));
  }

  const esRevision = paso === "revision" && previa !== null && borrador !== null;

  return (
    <AppModal
      open
      onOpenChange={(abierto) => {
        if (!abierto && !confirmar.isPending && !previsualizar.isPending) onCerrar();
      }}
      title="IMPORTAR XML / RIDE"
      description={esRevision ? "PASO 2 DE 2: REVISIÓN" : "PASO 1 DE 2: ARCHIVO"}
      size="xl"
      footer={
        esRevision ? (
          <>
            <AppButton variant="outline" onClick={volverAArchivo} disabled={confirmar.isPending}>
              VOLVER
            </AppButton>
            <AppButton variant="outline" onClick={onCerrar} disabled={confirmar.isPending}>
              CANCELAR
            </AppButton>
            <AppButton onClick={confirmarImportacion} loading={confirmar.isPending} className="ml-auto">
              CONFIRMAR
            </AppButton>
          </>
        ) : (
          <>
            <AppButton variant="outline" onClick={onCerrar} disabled={previsualizar.isPending}>
              CANCELAR
            </AppButton>
            <AppButton onClick={siguiente} loading={previsualizar.isPending} disabled={!archivo} className="ml-auto">
              SIGUIENTE
            </AppButton>
          </>
        )
      }
    >
      {esRevision ? (
        <div className="flex flex-col gap-4">
          {errorConfirmar ? (
            <Alert variant="destructive">
              <AlertDescription>{errorConfirmar}</AlertDescription>
            </Alert>
          ) : null}
          <RevisarImportacionCompra previa={previa} borrador={borrador} onCambiar={setBorrador} />
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <p className="text-sm uppercase text-muted-foreground">
            SUBA EL XML DEL COMPROBANTE ELECTRÓNICO O SU RIDE EN PDF. TAMAÑO MÁXIMO: 2 MB.
          </p>
          <FormField label="ARCHIVO" htmlFor="importar-compra-archivo" required error={errorArchivo ?? undefined}>
            <Input
              id="importar-compra-archivo"
              type="file"
              accept=".xml,.pdf,application/xml,application/pdf"
              onChange={(evento) => {
                const seleccionado = evento.target.files?.[0] ?? null;
                setArchivo(seleccionado);
                setErrorArchivo(seleccionado ? validarArchivo(seleccionado) : null);
              }}
            />
          </FormField>
          {archivo && !errorArchivo ? (
            <p className="text-sm font-medium break-all uppercase">
              {archivo.name} · {Math.ceil(archivo.size / 1024)} KB
            </p>
          ) : null}
        </div>
      )}
    </AppModal>
  );
}
