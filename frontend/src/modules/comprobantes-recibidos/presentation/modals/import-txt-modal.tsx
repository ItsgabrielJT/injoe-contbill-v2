"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import { MAX_BYTES_TXT } from "../../domain/labels";
import { useImportarTxt } from "../hooks/use-import-job";
import { mensajeError } from "../errors";

export interface ImportTxtModalProps {
  open: boolean;
  onClose: () => void;
  /** Id del job creado (202): la sección muestra su panel de progreso. */
  onCreado: (jobId: number) => void;
}

/** Carga del TXT de comprobantes recibidos del SRI (máximo 2 MB). */
export function ImportTxtModal({ open, onClose, onCreado }: Readonly<ImportTxtModalProps>) {
  const importar = useImportarTxt();
  const [archivo, setArchivo] = useState<File | null>(null);
  const [errorLocal, setErrorLocal] = useState<string | null>(null);

  function seleccionar(siguiente: File | null) {
    setErrorLocal(null);
    if (siguiente && siguiente.size > MAX_BYTES_TXT) {
      setErrorLocal("El archivo supera el tamaño máximo de 2 MB");
      setArchivo(null);
      return;
    }
    if (siguiente && !siguiente.name.toLowerCase().endsWith(".txt")) {
      setErrorLocal("El archivo no tiene extensión .txt");
      setArchivo(null);
      return;
    }
    setArchivo(siguiente);
  }

  function cerrar() {
    setArchivo(null);
    setErrorLocal(null);
    importar.reset();
    onClose();
  }

  function enviar() {
    if (archivo === null) return;
    importar.mutate(archivo, {
      onSuccess: (jobId) => {
        onCreado(jobId);
        cerrar();
      },
    });
  }

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) cerrar();
      }}
      title="Cargar TXT del SRI"
      description="Sube el TXT de comprobantes recibidos descargado del SRI. La carga corre en segundo plano y solo se importan facturas."
      size="md"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={cerrar} disabled={importar.isPending} className="ml-auto">
            Cancelar
          </AppButton>
          <AppButton type="button" loading={importar.isPending} disabled={archivo === null} onClick={enviar}>
            Cargar TXT
          </AppButton>
        </>
      }
    >
      <div className="flex flex-col gap-2">
        <Label htmlFor="importar-txt-archivo" className="text-sm font-medium">
          Archivo TXT
        </Label>
        <Input
          id="importar-txt-archivo"
          type="file"
          accept=".txt,text/plain"
          onChange={(event) => seleccionar(event.target.files?.[0] ?? null)}
        />
        <p className="text-xs text-muted-foreground">Máximo 2 MB.</p>
      </div>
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
