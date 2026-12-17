"use client";

import { DownloadIcon } from "lucide-react";
import Link from "next/link";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { SectionCard } from "@/shared/components/section-card";
import { Input } from "@/shared/components/ui/input";
import { Label } from "@/shared/components/ui/label";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import { aMayusculas, formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type { TipoTercero } from "../../domain/entities";
import { RESUMEN_CARTERA_KEY } from "../../domain/query-keys";
import { carteraInfo, tipoDocumentoLabel } from "../../domain/status";
import { enlaceComprobante } from "../../domain/enlaces";
import { hoyLocal, inicioAnioLocal } from "../../domain/fechas";
import { resumenCarteraApi } from "../../infrastructure/resumen-cartera-api";

const TEXTO_VACIO = "—";
const MENSAJE_PDF_ERROR = "NO SE PUDO DESCARGAR EL ESTADO DE CUENTA. INTÉNTELO DE NUEVO.";

function Kpi({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: number }>) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-border bg-card-2 p-3">
      <span className="text-xs text-muted-foreground">{etiqueta}</span>
      <span className="text-lg font-semibold tabular-nums">{formatearDinero(valor)}</span>
    </div>
  );
}

function Dato({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: string }>) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className="text-sm font-medium break-words">{valor}</dd>
    </div>
  );
}

interface EstadoCuentaDrawerProps {
  tipo: TipoTercero;
  terceroId: number | null;
  onCerrar: () => void;
}

/** Drawer ESTADO DE CUENTA: rango de fechas, KPIs, movimientos con saldo corrido, cuotas pendientes y PDF. */
export function EstadoCuentaDrawer({ tipo, terceroId, onCerrar }: Readonly<EstadoCuentaDrawerProps>) {
  const [fechaDesde, setFechaDesde] = useState(inicioAnioLocal);
  const [fechaHasta, setFechaHasta] = useState(hoyLocal);
  const [descargando, setDescargando] = useState(false);
  const rangoValido = fechaDesde !== "" && fechaHasta !== "" && fechaDesde <= fechaHasta;

  const consulta = useQuery({
    queryKey: [RESUMEN_CARTERA_KEY, tipo, "estado-cuenta", terceroId, fechaDesde, fechaHasta],
    queryFn: () => resumenCarteraApi.obtenerEstadoCuenta(tipo, terceroId as number, fechaDesde, fechaHasta),
    enabled: terceroId !== null && rangoValido,
    placeholderData: keepPreviousData,
  });

  const datos = consulta.data;
  const nombre = datos ? aMayusculas(datos.tercero.nombre) ?? datos.tercero.nombre : "ESTADO DE CUENTA";
  const esProveedor = tipo === "proveedores";

  async function descargarPdf() {
    if (terceroId === null || !rangoValido) return;
    setDescargando(true);
    try {
      await resumenCarteraApi.descargarEstadoCuentaPdf(tipo, terceroId, fechaDesde, fechaHasta);
    } catch (error) {
      toast.error(isApiError(error) ? error.message : MENSAJE_PDF_ERROR);
    } finally {
      setDescargando(false);
    }
  }

  return (
    <AppDrawer
      open={terceroId !== null}
      onOpenChange={(siguiente) => (siguiente ? undefined : onCerrar())}
      title={nombre}
      description="ESTADO DE CUENTA"
      width="xl"
    >
      <div className="flex flex-col gap-4 uppercase">
        <SectionCard dense title="RANGO DE FECHAS">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="estado-cuenta-desde">FECHA DESDE</Label>
              <Input
                id="estado-cuenta-desde"
                type="date"
                className="w-44"
                value={fechaDesde}
                max={fechaHasta || undefined}
                onChange={(evento) => setFechaDesde(evento.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="estado-cuenta-hasta">FECHA HASTA</Label>
              <Input
                id="estado-cuenta-hasta"
                type="date"
                className="w-44"
                value={fechaHasta}
                min={fechaDesde || undefined}
                onChange={(evento) => setFechaHasta(evento.target.value)}
              />
            </div>
            <AppButton
              type="button"
              variant="outline"
              size="md"
              loading={descargando}
              disabled={!rangoValido || terceroId === null}
              leftIcon={<DownloadIcon className="h-4 w-4" aria-hidden="true" />}
              onClick={() => void descargarPdf()}
            >
              DESCARGAR PDF
            </AppButton>
          </div>
          {!rangoValido ? <p className="mt-3 text-sm text-destructive">LA FECHA DESDE NO PUEDE SER POSTERIOR A LA FECHA HASTA.</p> : null}
        </SectionCard>

        {consulta.isPending && rangoValido ? <p className="text-sm text-muted-foreground">CARGANDO ESTADO DE CUENTA…</p> : null}
        {consulta.isError ? <p className="text-sm text-destructive">NO SE PUDO CARGAR EL ESTADO DE CUENTA.</p> : null}

        {datos ? (
          <>
            <SectionCard dense title="DATOS DEL TERCERO">
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Dato etiqueta="NOMBRE" valor={datos.tercero.nombre} />
                <Dato etiqueta="IDENTIFICACIÓN" valor={textoOpcional(datos.tercero.identificacion)} />
                <Dato etiqueta="TELÉFONO" valor={textoOpcional(datos.tercero.telefono)} />
                <Dato etiqueta="E-MAIL" valor={textoOpcional(datos.tercero.correo)} />
              </dl>
            </SectionCard>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Kpi etiqueta="SALDO INICIAL" valor={datos.saldoInicial} />
              <Kpi etiqueta="CARGOS" valor={datos.cargos} />
              <Kpi etiqueta="ABONOS" valor={datos.abonos} />
              <Kpi etiqueta="SALDO FINAL" valor={datos.saldoFinal} />
            </div>

            <SectionCard dense title="MOVIMIENTOS">
              {datos.movimientos.length === 0 ? (
                <p className="text-sm text-muted-foreground">SIN MOVIMIENTOS EN EL RANGO.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left">
                        <th className="px-2 py-2 font-semibold">FECHA</th>
                        <th className="px-2 py-2 font-semibold">TIPO</th>
                        <th className="px-2 py-2 font-semibold">COMPROBANTE</th>
                        <th className="px-2 py-2 font-semibold">DETALLE</th>
                        <th className="px-2 py-2 text-right font-semibold">$ CARGO</th>
                        <th className="px-2 py-2 text-right font-semibold">$ ABONO</th>
                        <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                      </tr>
                    </thead>
                    <tbody>
                      {datos.movimientos.map((movimiento, indice) => (
                        <tr key={`${movimiento.fecha}-${movimiento.comprobante}-${indice}`} className="border-b border-border/60">
                          <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(movimiento.fecha)}</td>
                          <td className="px-2 py-2 whitespace-nowrap">{movimiento.tipo}</td>
                          <td className="px-2 py-2 whitespace-nowrap">
                            {(() => {
                              const href = enlaceComprobante(movimiento.documentoTipo, movimiento.documentoId);
                              return href ? (
                                <Link href={href} className="font-medium text-primary underline-offset-4 hover:underline">
                                  {textoOpcional(movimiento.comprobante)}
                                </Link>
                              ) : (
                                textoOpcional(movimiento.comprobante)
                              );
                            })()}
                          </td>
                          <td className="px-2 py-2">{textoOpcional(movimiento.detalle)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(movimiento.cargo)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(movimiento.abono)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(movimiento.saldo)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </SectionCard>

            <SectionCard dense title="CUOTAS PENDIENTES">
              {datos.cuotasPendientes.length === 0 ? (
                <p className="text-sm text-muted-foreground">SIN CUOTAS PENDIENTES A LA FECHA HASTA.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left">
                        <th className="px-2 py-2 font-semibold">TIPO DCTO.</th>
                        <th className="px-2 py-2 font-semibold">NÚMERO</th>
                        <th className="px-2 py-2 font-semibold"># CUOTA</th>
                        <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                        <th className="px-2 py-2 text-right font-semibold">DÍAS</th>
                        <th className="px-2 py-2 text-right font-semibold">$ CUOTA</th>
                        {esProveedor ? <th className="px-2 py-2 text-right font-semibold">$ RETENCIÓN</th> : null}
                        <th className="px-2 py-2 text-right font-semibold">$ PAGADO</th>
                        <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                        <th className="px-2 py-2 font-semibold">CARTERA</th>
                      </tr>
                    </thead>
                    <tbody>
                      {datos.cuotasPendientes.map((cuota) => {
                        const cartera = carteraInfo(cuota.cartera);
                        return (
                          <tr key={cuota.id} className="border-b border-border/60">
                            <td className="px-2 py-2 whitespace-nowrap">{tipoDocumentoLabel(cuota.tipoDocumento)}</td>
                            <td className="px-2 py-2 whitespace-nowrap">{textoOpcional(cuota.numeroDocumento)}</td>
                            <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                            <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                            <td className="px-2 py-2 text-right tabular-nums">{cuota.dias ?? TEXTO_VACIO}</td>
                            <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                            {esProveedor ? <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.retencion)}</td> : null}
                            <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.pagado)}</td>
                            <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                            <td className="px-2 py-2">
                              <DocumentStatusChip tone={cartera.tone} label={cartera.label} />
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="mt-3 text-sm font-semibold">
                SALDO PENDIENTE DE CUOTAS: <span className="tabular-nums">{formatearDinero(datos.saldoPendienteCuotas)}</span>
              </p>
            </SectionCard>
          </>
        ) : null}
      </div>
    </AppDrawer>
  );
}

function textoOpcional(valor: string | null | undefined): string {
  return valor ? valor : TEXTO_VACIO;
}
