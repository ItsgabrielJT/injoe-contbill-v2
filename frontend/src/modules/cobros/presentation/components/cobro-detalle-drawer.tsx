"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { BanIcon, FileTextIcon } from "lucide-react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { AuditSection } from "@/shared/components/audit-section";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { SectionCard } from "@/shared/components/section-card";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { formatearDinero, formatearFecha, formatearFechaHora } from "@/shared/lib/formato";
import { cn } from "@/shared/lib/utils";
import type { CuotaAfectadaCobro, DetalleCobro } from "../../domain/entities";
import { estadoCobroInfo } from "../../domain/status";
import { cobrosApi } from "../../infrastructure/cobros-api";
import { aFormatoOracion } from "@/shared/lib/formato";

const TEXTO_VACIO = "—";

interface CobroDetalleDrawerProps {
  abierto: boolean;
  onCerrar: () => void;
  cargando: boolean;
  error: string | null;
  detalle: DetalleCobro | undefined;
  onAnular: () => void;
}

function Dato({ etiqueta, valor, mayusculas = true }: Readonly<{ etiqueta: string; valor: string; mayusculas?: boolean }>) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className={cn("text-sm font-medium break-words", mayusculas && "uppercase")}>{valor}</dd>
    </div>
  );
}

function Seccion({ titulo, children }: Readonly<{ titulo: string; children: ReactNode }>) {
  return <SectionCard dense title={titulo}>{children}</SectionCard>;
}

/** Enlace a la factura de la cuota (CxC: el documento es siempre FAC). */
function enlaceDocumento(cuota: CuotaAfectadaCobro): string {
  return `/facturacion?factura=${cuota.documentoId}`;
}

/** Drawer de detalle de cobro: cabecera, botones ANULAR y PDF, y secciones de trazabilidad. */
export function CobroDetalleDrawer({ abierto, onCerrar, cargando, error, detalle, onAnular }: Readonly<CobroDetalleDrawerProps>) {
  const titulo = detalle ? `Cobro ${String(detalle.numero).padStart(9, "0")}`.toUpperCase() : "Cobro";
  const estado = detalle ? estadoCobroInfo(detalle.estado) : null;

  async function descargarPdf(id: number) {
    try {
      await cobrosApi.descargarPdf(id);
    } catch (fallo) {
      toast.error(isApiError(fallo) ? aFormatoOracion(fallo.message) : "No se pudo generar el PDF");
    }
  }

  return (
    <AppDrawer open={abierto} onOpenChange={(siguiente) => (siguiente ? undefined : onCerrar())} title={titulo} description="Detalle de cobro" width="xl">
      {cargando ? <p className="text-sm text-muted-foreground">Cargando cobro…</p> : null}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {detalle ? (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            {estado ? <DocumentStatusChip tone={estado.tone} label={estado.label} /> : null}
            {detalle.banderas.puedeAnular ? (
              <AppButton size="sm" variant="danger" leftIcon={<BanIcon className="h-4 w-4" />} onClick={onAnular}>
                Anular
              </AppButton>
            ) : null}
            <AppButton
              size="sm"
              variant="outline"
              leftIcon={<FileTextIcon className="h-4 w-4" />}
              onClick={() => void descargarPdf(detalle.id)}
            >
              PDF
            </AppButton>
          </div>

          <Seccion titulo="Datos del cobro">
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Dato etiqueta="Cliente" valor={`${detalle.cliente.nombre} · ${detalle.cliente.identificacion}`} />
              <Dato etiqueta="Fecha de cobro" valor={formatearFecha(detalle.fecha) || TEXTO_VACIO} />
              <Dato etiqueta="Procesado por" valor={detalle.procesadoPor ?? TEXTO_VACIO} />
              <Dato etiqueta="Procesado en" valor={formatearFechaHora(detalle.procesadoEn) || TEXTO_VACIO} />
              <Dato etiqueta="Descripción" valor={detalle.descripcion ?? TEXTO_VACIO} />
              <Dato etiqueta="$ total" valor={formatearDinero(detalle.total)} />
            </dl>
          </Seccion>

          <Seccion titulo="Formas de cobro">
            {detalle.formas.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin formas de cobro.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold">FORMA</th>
                      <th className="px-2 py-2 font-semibold">CUENTA BANCARIA</th>
                      <th className="px-2 py-2 font-semibold">NÚMERO</th>
                      <th className="px-2 py-2 text-right font-semibold">MONTO</th>
                      <th className="px-2 py-2 font-semibold">ESTADO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.formas.map((forma) => (
                      <tr key={forma.id} className="border-b border-border/60">
                        <td className="px-2 py-2 uppercase">{forma.formaPago.nombre}</td>
                        <td className="px-2 py-2 uppercase">
                          {forma.cuentaBancaria ? `${forma.cuentaBancaria.banco ?? TEXTO_VACIO} · ${forma.cuentaBancaria.numero ?? TEXTO_VACIO}` : TEXTO_VACIO}
                        </td>
                        <td className="px-2 py-2 uppercase">{forma.numeroDocumento || TEXTO_VACIO}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(forma.monto)}</td>
                        <td className="px-2 py-2">{forma.vigente ? "Vigente" : "Anulada"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Seccion>

          <Seccion titulo="Cuotas afectadas">
            {detalle.cuotas.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin cuotas afectadas.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold">DOCUMENTO</th>
                      <th className="px-2 py-2 font-semibold"># CUOTA</th>
                      <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                      <th className="px-2 py-2 text-right font-semibold">$ APLICADO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.cuotas.map((cuota) => (
                      <tr key={`${cuota.cuotaId}`} className="border-b border-border/60">
                        <td className="px-2 py-2 whitespace-nowrap">
                          <Link href={enlaceDocumento(cuota)} className="font-medium text-primary uppercase underline-offset-4 hover:underline">
                            {`${cuota.tipoDocumento} ${cuota.numeroDocumento ?? TEXTO_VACIO}`}
                          </Link>
                        </td>
                        <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                        <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento) || TEXTO_VACIO}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Seccion>

          <Seccion titulo="Trazabilidad">
            {detalle.trazabilidad.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin movimientos registrados.</p>
            ) : (
              <ul className="flex flex-col gap-2 text-sm">
                {detalle.trazabilidad.map((linea, indice) => (
                  <li key={`${indice}-${linea}`} className="break-words">
                    {linea}
                  </li>
                ))}
              </ul>
            )}
          </Seccion>

          <Seccion titulo="Anulación">
            {detalle.anulacion ? (
              <dl className="grid gap-3 sm:grid-cols-3">
                <Dato etiqueta="Motivo" valor={detalle.anulacion.motivo} />
                <Dato etiqueta="Usuario" valor={detalle.anulacion.usuario ?? TEXTO_VACIO} />
                <Dato etiqueta="Fecha" valor={formatearFechaHora(detalle.anulacion.fecha) || TEXTO_VACIO} />
              </dl>
            ) : (
              <p className="text-sm text-muted-foreground">El cobro no está anulado.</p>
            )}
          </Seccion>

          <AuditSection
            audit={{
              createdByName: detalle.auditoria.creadoPor,
              createdAt: detalle.auditoria.creadoEn,
              updatedByName: detalle.auditoria.actualizadoPor,
              updatedAt: detalle.auditoria.actualizadoEn,
              deletedByName: detalle.auditoria.eliminadoPor,
              deletedAt: detalle.auditoria.eliminadoEn,
            }}
          />
        </div>
      ) : null}
    </AppDrawer>
  );
}
