"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import type { ResultadoCarga } from "../../domain/entities";
import { MAX_ARCHIVOS_XML } from "../../domain/labels";
import { useImportarXml } from "../hooks/use-cargas";
import { LoadResultsList } from "../sections/load-results-list";
import { mensajeError } from "../errors";

export interface ImportXmlModalProps {
  open: boolean;
  onClose: () => void;
}

/** Carga de uno o varios XML de factura. El resultado se muestra por archivo. */
export function ImportXmlModal({ open, onClose }: Readonly<ImportXmlModalProps>) {
  const importar = useImportarXml();
  const [archivos, setArchivos] = useState<File[]>([]);
  const [resultados, setResultados] = useState<ResultadoCarga[] | null>(null);
  const [errorLocal, setErrorLocal] = useState<string | null>(null);

  function cerrar() {
    setArchivos([]);
    setResultados(null);
    setErrorLocal(null);
    importar.reset();
    onClose();
  }

  function seleccionar(lista: File[]) {
    setErrorLocal(null);
    if (lista.length > MAX_ARCHIVOS_XML) {
      setErrorLocal(`Máximo ${MAX_ARCHIVOS_XML} archivos XML por solicitud`);
      setArchivos([]);
      return;
    }
    setArchivos(lista);
  }

  function enviar() {
    importar.mutate(archivos, {
      onSuccess: (filas) => setResultados(filas),
    });
  }

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) cerrar();
      }}
      title="Cargar XML"
      description="Selecciona uno o varios XML de factura autorizada. Cada archivo válido crea un comprobante recibido."
      size="md"
      footer={
        resultados ? (
          <AppButton type="button" className="ml-auto" onClick={cerrar}>
            Cerrar
          </AppButton>
        ) : (
          <>
            <AppButton type="button" variant="outline" onClick={cerrar} disabled={importar.isPending} className="ml-auto">
              Cancelar
            </AppButton>
            <AppButton type="button" loading={importar.isPending} disabled={archivos.length === 0} onClick={enviar}>
              Cargar XML
            </AppButton>
          </>
        )
      }
    >
      {resultados ? (
        <LoadResultsList resultados={resultados} />
      ) : (
        <div className="flex flex-col gap-2">
          <Label htmlFor="importar-xml-archivos" className="text-sm font-medium">
            Archivos XML
          </Label>
          <Input
            id="importar-xml-archivos"
            type="file"
            multiple
            accept=".xml,text/xml,application/xml"
            onChange={(event) => seleccionar(Array.from(event.target.files ?? []))}
          />
          <p className="text-xs text-muted-foreground">
            {archivos.length > 0 ? `${archivos.length} archivo(s) seleccionado(s)` : "Ningún archivo seleccionado"}
          </p>
        </div>
      )}
      {errorLocal !== null ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{errorLocal}</AlertDescription>
        </Alert>
      ) : null}
      {importar.isError ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{mensajeError(importar.error)}</AlertDescription>
        </Alert>
      ) : null}
    </AppModal>
  );
}
