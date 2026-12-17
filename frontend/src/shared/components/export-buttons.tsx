"use client";

import { FileSpreadsheetIcon, FileTextIcon, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { httpDescargar, type QueryParams } from "@/shared/infrastructure/http/http-client";
import { isApiError } from "@/shared/infrastructure/http/http-error";

export type ExportFormat = "xlsx" | "pdf";

const FORMAT_META: Record<ExportFormat, { label: string; icon: LucideIcon; iconClass: string }> = {
  xlsx: { label: "Excel", icon: FileSpreadsheetIcon, iconClass: "text-status-success-fg" },
  pdf: { label: "PDF", icon: FileTextIcon, iconClass: "text-status-danger-fg" },
};

const GENERIC_EXPORT_ERROR = "No se pudo exportar el archivo. Inténtalo de nuevo.";

export interface ExportButtonsProps {
  endpoint: string;
  /** Filtros actuales. Solo se envían valores primitivos o listas de texto/números. */
  params: Record<string, unknown>;
  /** Columnas a exportar (claves de export). Se envían separadas por coma. */
  columns?: string[];
  formats?: ExportFormat[];
  disabled?: boolean;
  /** Nombre del parámetro del formato en la petición. Por defecto "format". */
  formatParam?: string;
}

function toQueryParams(params: Record<string, unknown>): QueryParams {
  const result: QueryParams = {};
  for (const [key, value] of Object.entries(params)) {
    if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
      result[key] = value;
    } else if (Array.isArray(value)) {
      result[key] = value.filter((item): item is string | number => typeof item === "string" || typeof item === "number");
    }
  }
  return result;
}

/** Botones de exportación (Excel / PDF) que descargan el archivo con los filtros actuales. */
export function ExportButtons({
  endpoint,
  params,
  columns,
  formats = ["xlsx", "pdf"],
  disabled = false,
  formatParam = "format",
}: ExportButtonsProps) {
  const [busyFormat, setBusyFormat] = useState<ExportFormat | null>(null);

  async function handleExport(format: ExportFormat) {
    setBusyFormat(format);
    try {
      await httpDescargar(endpoint, {
        params: { ...toQueryParams(params), [formatParam]: format, columns: columns?.join(",") },
      });
    } catch (error) {
      toast.error(isApiError(error) ? error.message : GENERIC_EXPORT_ERROR);
    } finally {
      setBusyFormat(null);
    }
  }

  return (
    <>
      {formats.map((format) => {
        const meta = FORMAT_META[format];
        const Icon = meta.icon;
        return (
          <AppButton
            key={format}
            type="button"
            variant="outline"
            size="md"
            disabled={disabled}
            loading={busyFormat === format}
            title={meta.label}
            aria-label={meta.label}
            leftIcon={<Icon aria-hidden="true" className={meta.iconClass} />}
            onClick={() => void handleExport(format)}
          >
            <span className="max-md:hidden md:max-xl:hidden">{meta.label}</span>
          </AppButton>
        );
      })}
    </>
  );
}
