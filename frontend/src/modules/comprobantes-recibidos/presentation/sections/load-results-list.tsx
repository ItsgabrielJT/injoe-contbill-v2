import type { ResultadoCarga } from "../../domain/entities";
import { ESTADO_CARGA_INFO } from "../../domain/labels";

export interface LoadResultsListProps {
  resultados: ResultadoCarga[];
  /** Texto de referencia (nombre de archivo, clave o número de comprobante). */
  referencia?: (fila: ResultadoCarga) => string;
}

/** Resultado por archivo, clave o comprobante: creado, omitido o con error, con su motivo. */
export function LoadResultsList({ resultados, referencia = (fila) => fila.referencia }: Readonly<LoadResultsListProps>) {
  return (
    <ul className="flex flex-col gap-2">
      {resultados.map((fila) => (
        <li
          key={`${fila.referencia}-${fila.id ?? "x"}`}
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2"
        >
          <span className="min-w-0 break-all text-sm uppercase">{referencia(fila)}</span>
          <div className="flex items-center gap-2">
            {fila.motivo ? <span className="text-xs text-muted-foreground">{fila.motivo}</span> : null}
            <span className={ESTADO_CARGA_INFO[fila.estado].className}>{ESTADO_CARGA_INFO[fila.estado].label}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}
