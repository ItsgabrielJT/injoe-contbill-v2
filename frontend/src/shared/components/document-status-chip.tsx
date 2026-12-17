import { documentStatus, TONE_CHIP_CLASS, type DocumentStatusTone } from "@/shared/lib/document-status";
import { cn } from "@/shared/lib/utils";

interface DocumentStatusChipByToneProps {
  tone: DocumentStatusTone;
  label: string;
  statusKey?: undefined;
  fallbackLabel?: undefined;
}

interface DocumentStatusChipByKeyProps {
  /** Clave canónica de `DOCUMENT_STATUS` (p. ej. "PAID"). */
  statusKey: string;
  /** Etiqueta si la clave no existe en el catálogo. */
  fallbackLabel?: string;
  tone?: undefined;
  label?: undefined;
}

export type DocumentStatusChipProps = DocumentStatusChipByToneProps | DocumentStatusChipByKeyProps;

/** Chip de estado de documento. Acepta tono + etiqueta, o una clave del catálogo `statusKey`. */
export function DocumentStatusChip(props: Readonly<DocumentStatusChipProps>) {
  const resolved =
    props.statusKey !== undefined
      ? documentStatus(props.statusKey, props.fallbackLabel)
      : { label: props.label, tone: props.tone };

  return <span className={cn(TONE_CHIP_CLASS[resolved.tone], "normal-case")}>{resolved.label}</span>;
}
