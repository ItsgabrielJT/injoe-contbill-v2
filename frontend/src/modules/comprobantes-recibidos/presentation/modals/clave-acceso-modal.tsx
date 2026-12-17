"use client";

import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { TextareaField } from "@/shared/components/textarea-field";
import type { ResultadoCarga } from "../../domain/entities";
import { MAX_CLAVES_ACCESO, MENSAJE_CLAVE_ACCESO, PATRON_CLAVE_ACCESO } from "../../domain/labels";
import { useImportarClaves } from "../hooks/use-cargas";
import { LoadResultsList } from "../sections/load-results-list";
import { mensajeError } from "../errors";

export interface ClaveAccesoModalProps {
  open: boolean;
  onClose: () => void;
}

/** Carga por una o varias claves de acceso, una por línea. Valida 49 dígitos antes de enviar. */
export function ClaveAccesoModal({ open, onClose }: Readonly<ClaveAccesoModalProps>) {
  const importar = useImportarClaves();
  const [texto, setTexto] = useState("");
  const [errorForm, setErrorForm] = useState<string | null>(null);
  const [resultados, setResultados] = useState<ResultadoCarga[] | null>(null);

  function cerrar() {
    setTexto("");
    setErrorForm(null);
    setResultados(null);
    importar.reset();
    onClose();
  }

  function enviar() {
    const claves = texto
      .split(/\r?\n/)
      .map((linea) => linea.trim())
      .filter((linea) => linea !== "");
    if (claves.length === 0) {
      setErrorForm("Ingresa al menos una clave de acceso");
      return;
    }
    if (claves.length > MAX_CLAVES_ACCESO) {
      setErrorForm(`Máximo ${MAX_CLAVES_ACCESO} claves de acceso por solicitud`);
      return;
    }
    if (claves.some((clave) => !PATRON_CLAVE_ACCESO.test(clave))) {
      setErrorForm(MENSAJE_CLAVE_ACCESO);
      return;
    }
    setErrorForm(null);
    importar.mutate(claves, {
      onSuccess: (filas) => setResultados(filas),
    });
  }

  return (
    <AppModal
      open={open}
      onOpenChange={(siguiente) => {
        if (!siguiente) cerrar();
      }}
      title="Cargar por clave de acceso"
      description="Pega una o más claves de acceso de 49 dígitos, una por línea. Se consulta cada una en el SRI."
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
            <AppButton type="button" loading={importar.isPending} onClick={enviar}>
              Consultar y cargar
            </AppButton>
          </>
        )
      }
    >
      {resultados ? (
        <LoadResultsList resultados={resultados} />
      ) : (
        <TextareaField
          id="claves-acceso"
          label="Claves de acceso"
          uppercase={false}
          rows={6}
          placeholder="Una clave por línea"
          value={texto}
          error={errorForm ?? undefined}
          onChange={(event) => setTexto(event.target.value)}
        />
      )}
      {importar.isError ? (
        <Alert variant="destructive" role="alert" className="mt-3">
          <AlertDescription>{mensajeError(importar.error)}</AlertDescription>
        </Alert>
      ) : null}
    </AppModal>
  );
}
