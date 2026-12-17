"use client";

import type { ReactNode } from "react";
import { BanIcon, CheckIcon, FileTextIcon, PencilIcon, RefreshCwIcon, ReceiptIcon, Trash2Icon } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { AuditSection } from "@/shared/components/audit-section";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { SectionCard } from "@/shared/components/section-card";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { formatearDinero, formatearFecha, formatearFechaHora, formatearNumero } from "@/shared/lib/formato";
import type { DetalleNc } from "../../domain/entities";
import { estadoNcInfo, tipoNcLabel } from "../../domain/status";
import { notasCreditoProveedorApi } from "../../infrastructure/notas-credito-proveedor-api";
import { aFormatoOracion } from "@/shared/lib/formato";

const TEXTO_VACIO = "—";

interface NcDetalleDrawerProps {
  abierto: boolean;
  onCerrar: () => void;
  cargando: boolean;
  error: string | null;
  detalle: DetalleNc | undefined;
  onEditar: () => void;
  onProcesar: () => void;
  onReasignar: () => void;
  onAnular: () => void;
  onEliminar: () => void;
}

function Dato({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: string }>) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className="text-sm font-medium break-words">{valor}</dd>
    </div>
  );
}

function Seccion({ titulo, children }: Readonly<{ titulo: string; children: ReactNode }>) {
  return (
    <SectionCard dense title={titulo}>
      {children}
    </SectionCard>
  );
}

/** Resumen legible de una asignación guardada por el backend (pares clave: valor). */
function resumenAsignacion(registro: Record<string, unknown>): string {
  return Object.entries(registro)
    .map(([clave, valor]) => `${aFormatoOracion(clave)}: ${String(valor ?? TEXTO_VACIO)}`)
    .join(" · ");
}

/** Drawer de detalle de nota de crédito de proveedor: cabecera, botones de acción y secciones de trazabilidad. */
export function NcDetalleDrawer({
  abierto,
  onCerrar,
  cargando,
  error,
  detalle,
  onEditar,
  onProcesar,
  onReasignar,
  onAnular,
  onEliminar,
}: Readonly<NcDetalleDrawerProps>) {
  const titulo = detalle ? `N/C ${detalle.numero}` : "Nota de crédito";

  async function descargar(accion: () => Promise<void>) {
    try {
      await accion();
    } catch (fallo) {
      toast.error(isApiError(fallo) ? aFormatoOracion(fallo.message) : "No se pudo generar el PDF");
    }
  }

  const movimientosSalida = detalle?.movimientos.filter((m) => !m.esReverso) ?? [];
  const movimientosReverso = detalle?.movimientos.filter((m) => m.esReverso) ?? [];
  const estado = detalle ? estadoNcInfo(detalle.estado) : null;
  const aplicadoTotal = detalle?.cuotas.reduce((suma, cuota) => suma + cuota.monto, 0) ?? 0;

  return (
    <AppDrawer open={abierto} onOpenChange={(siguiente) => (siguiente ? undefined : onCerrar())} title={titulo} description="Nota de crédito de proveedor" width="xl">
      {cargando ? <p className="text-sm text-muted-foreground">Cargando nota de crédito…</p> : null}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {detalle ? (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            {estado ? <DocumentStatusChip tone={estado.tone} label={estado.label} /> : null}
            {detalle.banderas.puedeProcesar ? (
              <AppButton size="sm" leftIcon={<CheckIcon className="h-4 w-4" />} onClick={onProcesar}>
                Procesar
              </AppButton>
            ) : null}
            {detalle.banderas.puedeReasignar ? (
              <AppButton size="sm" variant="outline" leftIcon={<RefreshCwIcon className="h-4 w-4" />} onClick={onReasignar}>
                Reasignar
              </AppButton>
            ) : null}
            {detalle.banderas.puedeEditar ? (
              <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={onEditar}>
                Editar
              </AppButton>
            ) : null}
            {detalle.banderas.puedeAnular ? (
              <AppButton size="sm" variant="danger" leftIcon={<BanIcon className="h-4 w-4" />} onClick={onAnular}>
                Anular
              </AppButton>
            ) : null}
            {detalle.banderas.puedeEliminar ? (
              <AppButton size="sm" variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={onEliminar}>
                Eliminar
              </AppButton>
            ) : null}
            <AppButton size="sm" variant="outline" leftIcon={<FileTextIcon className="h-4 w-4" />} onClick={() => void descargar(() => notasCreditoProveedorApi.descargarPdf(detalle.id))}>
              PDF
            </AppButton>
            <Link
              href={`/compras?compra=${detalle.compra.id}`}
              className="inline-flex h-8 items-center gap-2 rounded-md border border-border px-3 text-sm font-medium hover:bg-muted"
            >
              <ReceiptIcon className="h-4 w-4" />
              Ver compra
            </Link>
          </div>

          <SectionCard dense title="Datos de la nota">
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Dato etiqueta="Compra" valor={detalle.compra.numero ?? TEXTO_VACIO} />
              <Dato etiqueta="Proveedor" valor={`${detalle.proveedor.nombre} · ${detalle.proveedor.identificacion}`} />
              <Dato etiqueta="Fecha emisión" valor={formatearFecha(detalle.fechaEmision) || TEXTO_VACIO} />
              <Dato etiqueta="Tipo N/C" valor={tipoNcLabel(detalle.tipo)} />
              <Dato etiqueta="Núm. autorización" valor={detalle.numeroAutorizacion ?? TEXTO_VACIO} />
              <Dato etiqueta="Clave de acceso" valor={detalle.claveAcceso ?? TEXTO_VACIO} />
              <Dato etiqueta="Código de motivo" valor={detalle.motivoCodigo ?? TEXTO_VACIO} />
              <Dato etiqueta="Motivo" valor={detalle.motivo ?? TEXTO_VACIO} />
              <Dato etiqueta="Observación" valor={detalle.observacion ?? TEXTO_VACIO} />
            </dl>
            <dl className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Dato etiqueta="Subtotal" valor={formatearDinero(detalle.totales.subtotal)} />
              <Dato etiqueta="I.V.A. (%)" valor={formatearDinero(detalle.totales.iva)} />
              <Dato etiqueta="Total" valor={formatearDinero(detalle.totales.total)} />
              <Dato etiqueta="Aplicado" valor={formatearDinero(aplicadoTotal)} />
              <Dato etiqueta="Aplicado el" valor={formatearFechaHora(detalle.aplicadoEn) || TEXTO_VACIO} />
              <Dato etiqueta="Procesado por" valor={detalle.procesado.por ?? TEXTO_VACIO} />
            </dl>
          </SectionCard>

          <Seccion titulo="Ítems">
            {detalle.items.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin ítems.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold">DESCRIPCIÓN</th>
                      <th className="px-2 py-2 text-right font-semibold">CANTIDAD</th>
                      <th className="px-2 py-2 text-right font-semibold">PRECIO</th>
                      <th className="px-2 py-2 font-semibold">BODEGA</th>
                      <th className="px-2 py-2 text-right font-semibold">TOTAL</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.items.map((item) => (
                      <tr key={item.id ?? `${item.compraItemId}`} className="border-b border-border/60">
                        <td className="px-2 py-2">{item.descripcion}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(item.cantidad)}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(item.precioUnitario)}</td>
                        <td className="px-2 py-2 whitespace-nowrap">{item.bodegaNombre ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(item.total)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Seccion>

          <Seccion titulo="Salida por devolución">
            {movimientosSalida.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin salidas por devolución.</p>
            ) : (
              <div className="flex flex-col gap-3">
                {movimientosSalida.map((movimiento) => (
                  <div key={movimiento.id} className="flex flex-col gap-1 text-sm">
                    <span className="font-medium break-words">{`${movimiento.descripcion} · bodega: ${movimiento.bodegaNombre ?? TEXTO_VACIO}`}</span>
                  </div>
                ))}
              </div>
            )}
          </Seccion>

          <Seccion titulo="Reverso">
            {movimientosReverso.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin reversos de inventario.</p>
            ) : (
              <div className="flex flex-col gap-3">
                {movimientosReverso.map((movimiento) => (
                  <div key={movimiento.id} className="flex flex-col gap-1 text-sm">
                    <span className="font-medium break-words">{`${movimiento.descripcion} · bodega: ${movimiento.bodegaNombre ?? TEXTO_VACIO}`}</span>
                    {movimiento.motivo ? <span className="text-muted-foreground">{`Motivo: ${movimiento.motivo}`}</span> : null}
                  </div>
                ))}
              </div>
            )}
          </Seccion>

          <Seccion titulo="Cuotas descontadas">
            {detalle.cuotas.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin cuotas descontadas. se aplican al procesar.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold"># CUOTA</th>
                      <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                      <th className="px-2 py-2 text-right font-semibold">$ DESCONTADO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.cuotas.map((cuota) => (
                      <tr key={cuota.cuotaId} className="border-b border-border/60">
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

          <Seccion titulo="Historial de reasignaciones">
            {detalle.reasignaciones.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin reasignaciones.</p>
            ) : (
              <div className="flex flex-col gap-3">
                {detalle.reasignaciones.map((cambio, indice) => (
                  <div key={`${cambio.cambiadoEn}-${indice}`} className="flex flex-col gap-1 text-sm">
                    <span className="font-medium">{`${formatearFechaHora(cambio.cambiadoEn)} · usuario: ${cambio.cambiadoPor ?? TEXTO_VACIO}`}</span>
                    <span className="text-muted-foreground">{`Antes: ${cambio.antes.map(resumenAsignacion).join(" | ") || TEXTO_VACIO}`}</span>
                    <span className="text-muted-foreground">{`Después: ${cambio.despues.map(resumenAsignacion).join(" | ") || TEXTO_VACIO}`}</span>
                  </div>
                ))}
              </div>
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
              <p className="text-sm text-muted-foreground">La nota no está anulada.</p>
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

