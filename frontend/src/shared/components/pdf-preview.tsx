"use client";

import { DownloadIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/shared/components/ui/button";
import { isApiError } from "@/shared/infrastructure/http/http-error";

const OBJECT_URL_REVOKE_DELAY_MS = 1000;

export interface PdfPreviewProps {
  /** Título de la sección, p. ej. "Vista previa del PDF". */
  title: string;
  /** Subtítulo bajo el título, p. ej. "Comprobante de la nota de venta". */
  description: string;
  /** Título accesible del iframe. */
  iframeTitle: string;
  /** Nombre del archivo al descargar, p. ej. "nota-venta-12.pdf". */
  downloadFilename: string;
  /** Texto del aviso cuando falla la generación sin mensaje del servidor. */
  genericErrorMessage: string;
  /** Texto mientras se genera el PDF. */
  loadingText?: string;
  /** Estado del PDF (p. ej. el resultado de un useQuery que devuelve un Blob). */
  pdf: { data?: Blob; isError: boolean; error: unknown };
}

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), OBJECT_URL_REVOKE_DELAY_MS);
}

/** Vista previa inline de un PDF (blob en iframe) con descarga. Los textos los fija el módulo que lo usa. */
export function PdfPreview({
  title,
  description,
  iframeTitle,
  downloadFilename,
  genericErrorMessage,
  loadingText = "Generando vista previa…",
  pdf,
}: Readonly<PdfPreviewProps>) {
  const blob = pdf.data ?? null;

  // Blob URL del PDF: se crea al recibir el blob y se revoca al cambiarlo o desmontar.
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  // URL cuyo iframe ya terminó de cargar; el overlay se oculta solo para esa URL.
  const [loadedUrl, setLoadedUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!blob) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(blob);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [blob]);

  const pdfError = pdf.error;
  useEffect(() => {
    if (pdfError) {
      toast.error(isApiError(pdfError) ? pdfError.message : genericErrorMessage);
    }
  }, [pdfError, genericErrorMessage]);

  const frameReady = previewUrl !== null && loadedUrl === previewUrl;
  const showOverlay = !frameReady;

  function handleDownload() {
    if (!blob) {
      return;
    }
    saveBlob(blob, downloadFilename);
  }

  return (
    <section className="flex flex-col gap-4 rounded-xl border border-border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h2 className="font-heading text-lg font-semibold text-foreground">{title}</h2>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>

        <Button className="uppercase" type="button" onClick={handleDownload} disabled={!blob}>
          <DownloadIcon aria-hidden="true" />
          Descargar PDF
        </Button>
      </div>

      <div className="relative h-[70vh] overflow-hidden rounded-lg bg-zinc-800">
        {previewUrl !== null ? (
          <iframe
            key={previewUrl}
            src={previewUrl}
            title={iframeTitle}
            className="h-full w-full border-0"
            onLoad={() => setLoadedUrl(previewUrl)}
          />
        ) : null}

        {showOverlay ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-zinc-800 px-6 text-center text-sm text-zinc-200">
            {pdf.isError ? (
              <span>{isApiError(pdf.error) ? pdf.error.message : genericErrorMessage}</span>
            ) : (
              <>
                <span className="size-8 animate-spin rounded-full border-4 border-zinc-500 border-t-white" aria-hidden="true" />
                <span role="status">{loadingText}</span>
              </>
            )}
          </div>
        ) : null}
      </div>
    </section>
  );
}
