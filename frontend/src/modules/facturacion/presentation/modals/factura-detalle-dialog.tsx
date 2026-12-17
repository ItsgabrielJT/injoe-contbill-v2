"use client";

import Link from "next/link";
import { useState } from "react";
import { Calculator, Check, Coins, Copy, Mail, Phone, RotateCcw, User, Warehouse, X } from "lucide-react";
import {
  codigoAmbienteSri,
  etiquetaAmbienteSri,
  nombreCliente,
  numeroAutorizacionSri,
  type CobroFactura,
  type CuentasPorCobrarFactura,
  type Factura,
  type MovimientoFactura,
} from "@/modules/facturacion/domain/entities";
import { ChipEstado } from "@/modules/facturacion/presentation/components/chip-estado";
import { NuevoCobroModal } from "@/modules/cobros/presentation/components/nuevo-cobro-modal";
import { PagosAplicadosTable, type PagoAplicadoFila } from "@/shared/components/pagos-aplicados-table";
import { Portal } from "@/shared/components/portal";
import { Button } from "@/shared/components/ui/button";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { formatearFecha, formatearFechaHora } from "@/shared/lib/formato";

function dinero(valor: number): string {
  return `$${valor.toFixed(2)}`;
}

async function copiarAlPortapapeles(texto: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(texto);
      return true;
    }
  } catch {
    // Clipboard API puede fallar sin permiso; se intenta el fallback.
  }
  try {
    const area = document.createElement("textarea");
    area.value = texto;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

function CampoNumeroAutorizacion({ numero }: { numero: string }) {
  const [copiado, setCopiado] = useState(false);

  async function copiar() {
    const ok = await copiarAlPortapapeles(numero);
    if (!ok) return;
    setCopiado(true);
    window.setTimeout(() => setCopiado(false), 2000);
  }

  return (
    <div className="space-y-1.5 rounded-xl border border-primary/25 bg-primary/5 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">N.° autorización SRI</p>
      <div className="flex items-start gap-2">
        <button
          type="button"
          onClick={copiar}
          className="flex-1 select-all break-all text-left font-mono text-xs leading-relaxed text-foreground"
          title="Copiar número de autorización"
        >
          {numero}
        </button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={copiar}
          title={copiado ? "Copiado" : "Copiar número de autorización"}
          aria-label="Copiar número de autorización"
          className="h-8 shrink-0 gap-1 px-2"
        >
          {copiado ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          {copiado ? "Copiado" : "Copiar"}
        </Button>
      </div>
    </div>
  );
}

interface Props {
  factura: Factura | null;
  onClose: () => void;
  /** Reintenta salida de inventario y CxC. Si lanza error, el diálogo lo muestra. */
  onReintentar?: (factura: Factura) => Promise<void>;
  /** Tras registrar un cobro desde el detalle: el padre recarga la factura. */
  onCobrado?: (factura: Factura) => Promise<void>;
}

/** Bloque de SALIDA o REVERSO de inventario con comprobante, fecha, bodega, usuario y motivo. */
function SeccionMovimientos({
  titulo,
  movimientos,
  cliente,
}: Readonly<{ titulo: string; movimientos: MovimientoFactura[] | undefined; cliente: string }>) {
  return (
    <section className="space-y-3 rounded-2xl border p-4 text-sm">
      <p className="font-semibold uppercase">{titulo}</p>
      {!movimientos || movimientos.length === 0 ? (
        <p className="uppercase text-muted-foreground">SIN MOVIMIENTOS.</p>
      ) : (
        movimientos.map((movimiento) => (
          <div key={movimiento.id} className="space-y-1.5 rounded-lg border border-border/60 p-3">
            <p className="font-medium uppercase">{movimiento.descripcion}</p>
            <p className="text-xs uppercase text-muted-foreground">
              {[
                `COMPROBANTE: ${movimiento.codigo}`,
                `FECHA: ${formatearFecha(movimiento.fecha) || "—"}`,
                `CLIENTE: ${cliente}`,
                movimiento.bodegaNombre ? `BODEGA: ${movimiento.bodegaNombre}` : null,
                `USUARIO: ${movimiento.usuario ?? "—"}`,
                movimiento.motivo ? `MOTIVO: ${movimiento.motivo}` : null,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <ul className="text-xs">
              {movimiento.lineas.map((linea, indice) => (
                <li key={`${movimiento.id}-${indice}`}>
                  {linea.producto} · {linea.cantidad.toFixed(2)}
                </li>
              ))}
            </ul>
          </div>
        ))
      )}
    </section>
  );
}

/** CUENTAS POR COBRAR de la factura: kpis, cuotas y enlace a la cartera (drawer del documento). */
function SeccionCuentasCobrar({ facturaId, cuentas, generadasEn }: Readonly<{ facturaId: number; cuentas: CuentasPorCobrarFactura | null | undefined; generadasEn: string | null }>) {
  return (
    <section className="space-y-3 rounded-2xl border p-4 text-sm">
      <p className="font-semibold uppercase">CUENTAS POR COBRAR</p>
      {cuentas ? (
        <>
          <dl className="grid gap-2 sm:grid-cols-3">
            <div><dt className="text-xs uppercase text-muted-foreground">TOTAL</dt><dd className="font-medium tabular-nums">{dinero(cuentas.total)}</dd></div>
            <div><dt className="text-xs uppercase text-muted-foreground">PAGADO</dt><dd className="font-medium tabular-nums">{dinero(cuentas.pagado)}</dd></div>
            <div><dt className="text-xs uppercase text-muted-foreground">SALDO</dt><dd className="font-medium tabular-nums">{dinero(cuentas.saldo)}</dd></div>
          </dl>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-sm">
              <thead className="bg-muted/40 text-xs uppercase text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 text-left"># CUOTA</th>
                  <th className="px-3 py-2 text-left">FECHA VENCE</th>
                  <th className="px-3 py-2 text-right">$ CUOTA</th>
                  <th className="px-3 py-2 text-right">$ PAGADO</th>
                  <th className="px-3 py-2 text-right">$ SALDO</th>
                  <th className="px-3 py-2 text-left">ESTADO</th>
                </tr>
              </thead>
              <tbody>
                {cuentas.cuotas.map((cuota) => (
                  <tr key={cuota.id} className="border-t">
                    <td className="px-3 py-2 tabular-nums">{cuota.numeroCuota}</td>
                    <td className="px-3 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{dinero(cuota.monto)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{dinero(cuota.pagado)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{dinero(cuota.saldo)}</td>
                    <td className="px-3 py-2 uppercase">{cuota.estado}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {generadasEn ? <p className="text-xs uppercase text-muted-foreground">GENERADAS: {formatearFechaHora(generadasEn)}</p> : null}
          <Link href={`/cuentas-por-cobrar?doc=FAC-${facturaId}`} className="inline-block font-medium uppercase text-primary underline-offset-4 hover:underline">
            VER EN CUENTAS POR COBRAR
          </Link>
        </>
      ) : (
        <p className="uppercase text-muted-foreground">SIN CUENTAS POR COBRAR.</p>
      )}
    </section>
  );
}

export function FacturaDetalleDialog({ factura, onClose, onReintentar, onCobrado }: Props) {
  const [reintentando, setReintentando] = useState(false);
  const [errorReintento, setErrorReintento] = useState<string | null>(null);
  const [cobrarAbierto, setCobrarAbierto] = useState(false);
  if (!factura) return null;

  async function reintentar(actual: Factura) {
    if (!onReintentar) return;
    setReintentando(true);
    setErrorReintento(null);
    try {
      await onReintentar(actual);
    } catch (err) {
      setErrorReintento(err instanceof ApiError ? err.message : "NO SE PUDO REINTENTAR LA OPERACIÓN");
    } finally {
      setReintentando(false);
    }
  }

  const cliente = nombreCliente(factura);
  const ambiente = factura.claveAcceso || factura.xmlContent
    ? codigoAmbienteSri(factura.claveAcceso, factura.xmlContent)
    : null;
  const numeroAutorizacion = numeroAutorizacionSri(factura);

  const puedeCobrar =
    factura.cuentasPorCobrar !== null &&
    factura.cuentasPorCobrar !== undefined &&
    factura.cuentasPorCobrar.saldo > 0 &&
    factura.estado !== "CANCELADA" &&
    factura.clienteId !== null;

  return (
    <>
    <Portal>
      {/* Mientras NUEVO COBRO está abierto, el detalle se oculta: el modal (z-50) quedaría debajo del overlay (z-[80]). */}
      <div style={cobrarAbierto ? { display: "none" } : undefined} className="fixed inset-0 z-[80] flex items-end sm:items-center justify-center p-0 sm:p-4">
        <div className="absolute inset-0 bg-black/50" onClick={onClose} />
        <div className="relative flex max-h-[94dvh] w-full max-w-6xl flex-col overflow-hidden rounded-t-2xl bg-card shadow-elegant sm:rounded-2xl">
          <div className="flex items-start justify-between gap-3 border-b px-5 py-4">
            <div>
              <h2 className="text-xl font-semibold">Factura #{factura.numero}</h2>
              <p className="text-sm text-muted-foreground">{cliente}</p>
            </div>
            <div className="flex items-center gap-2">
              {puedeCobrar ? (
                <Button size="sm" onClick={() => setCobrarAbierto(true)}>
                  <Coins className="mr-2 h-4 w-4" />
                  COBRAR
                </Button>
              ) : null}
              <ChipEstado estado={factura.estado} />
              <Button variant="ghost" size="icon" title="Cerrar" onClick={onClose}><X className="h-4 w-4" /></Button>
            </div>
          </div>

          <div className="space-y-5 overflow-y-auto px-5 py-5">
            {factura.errorInventario || factura.errorCuentasCobrar || factura.reintentarAutomaticos ? (
              <section className="space-y-2 rounded-2xl border border-destructive/40 bg-destructive/5 p-4 text-sm">
                <p className="font-semibold uppercase text-destructive">UNA OPERACIÓN AUTOMÁTICA NO SE COMPLETÓ</p>
                {factura.errorInventario ? <p><span className="font-medium uppercase">INVENTARIO:</span> {factura.errorInventario}</p> : null}
                {factura.errorCuentasCobrar ? <p><span className="font-medium uppercase">CUENTAS POR COBRAR:</span> {factura.errorCuentasCobrar}</p> : null}
                {errorReintento ? <p className="text-destructive">{errorReintento}</p> : null}
                {onReintentar ? (
                  <Button size="sm" variant="outline" disabled={reintentando} onClick={() => void reintentar(factura)}>
                    <RotateCcw className="mr-2 h-4 w-4" />
                    {reintentando ? "REINTENTANDO…" : "REINTENTAR"}
                  </Button>
                ) : null}
              </section>
            ) : null}
            <div className="grid gap-5 xl:grid-cols-[280px_minmax(0,1fr)]">
              <div className="space-y-4">
                <section className="rounded-2xl border-2 border-primary/30 bg-primary/10 p-4">
                  <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-primary"><User className="h-4 w-4" /> Cliente</p>
                  <p className="text-lg font-bold uppercase leading-tight">{cliente}</p>
                  <p className="mt-2 text-sm text-muted-foreground">ID: {factura.tipoReceptor === "consumidor_final" ? "9999999999999" : factura.clienteIdentificacion || "—"}</p>
                  <div className="mt-3 space-y-1.5 text-sm">
                    <p className="flex items-center gap-2"><Mail className="h-3.5 w-3.5 text-muted-foreground" /> {factura.clienteCorreo || "Sin correo"}</p>
                    <p className="flex items-center gap-2"><Phone className="h-3.5 w-3.5 text-muted-foreground" /> {factura.clienteTelefono || "Sin teléfono"}</p>
                  </div>
                </section>
                <section className="rounded-2xl border p-4 space-y-3 text-sm">
                  <p className="font-semibold">Detalle de pago</p>
                  <div className="flex justify-between"><span className="text-muted-foreground">Forma de pago</span><span className="font-medium">{factura.formaPagoNombre || "—"}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Emisión</span><span>{factura.fechaEmision}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Vencimiento</span><span>{factura.fechaVencimiento || "—"}</span></div>
                  {factura.fechaAutorizacion && (
                    <div className="flex justify-between"><span className="text-muted-foreground">Fecha de autorización</span><span>{factura.fechaAutorizacion.slice(0, 10)}</span></div>
                  )}
                  {numeroAutorizacion && <CampoNumeroAutorizacion numero={numeroAutorizacion} />}
                  {ambiente && (
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Ambiente SRI</span>
                      <span>{etiquetaAmbienteSri(ambiente)} ({ambiente})</span>
                    </div>
                  )}
                </section>
              </div>

              <div className="overflow-hidden rounded-2xl border">
                <div className="border-b px-4 py-3 text-sm font-semibold">Ítems de la factura</div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] text-sm">
                    <thead className="bg-muted/40 text-xs uppercase text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 text-left">Código</th>
                        <th className="px-3 py-2 text-left">Descripción</th>
                        <th className="px-3 py-2 text-left">Bodega</th>
                        <th className="px-3 py-2 text-right">Cantidad</th>
                        <th className="px-3 py-2 text-right">P. unitario</th>
                        <th className="px-3 py-2 text-right">Desc.</th>
                        <th className="px-3 py-2 text-right">IVA</th>
                        <th className="px-3 py-2 text-right">Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {factura.items.map((item) => (
                        <tr key={item.id} className="border-t">
                          <td className="px-3 py-2 font-mono text-xs">{item.codigo || "—"}</td>
                          <td className="px-3 py-2">{item.descripcion}</td>
                          <td className="px-3 py-2">
                            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                              {item.productoId && item.aplicaInventario ? <Warehouse className="h-3.5 w-3.5" /> : null}
                              {item.productoId
                                ? item.aplicaInventario
                                  ? item.bodegaNombre || "Sin bodega"
                                  : "No aplica"
                                : "Servicio"}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-right tabular-nums">{item.cantidad.toFixed(2)}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{dinero(item.precioUnitario)}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{item.descuentoPorcentaje.toFixed(2)}%</td>
                          <td className="px-3 py-2 text-right tabular-nums">{dinero(item.ivaAmount)}</td>
                          <td className="px-3 py-2 text-right font-medium tabular-nums">{dinero(item.total)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <section className="rounded-2xl border p-4 space-y-2 text-sm">
                <p className="font-semibold">Desglose de impuestos</p>
                <div className="flex justify-between"><span className="text-muted-foreground">Subtotal 15%</span><span>{dinero(factura.subtotal15)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Subtotal 5%</span><span>{dinero(factura.subtotal5)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Subtotal 0%</span><span>{dinero(factura.subtotal0)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">No objeto</span><span>{dinero(factura.subtotalObjeto)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Exento</span><span>{dinero(factura.subtotalExento)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">IVA 15%</span><span>{dinero(factura.iva15)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">IVA 5%</span><span>{dinero(factura.iva5)}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">IVA 0%</span><span>{dinero(factura.iva0)}</span></div>
              </section>
              <section className="overflow-hidden rounded-2xl border shadow-sm">
                <div className="flex items-center gap-2 bg-primary px-4 py-3 text-primary-foreground">
                  <Calculator className="h-4 w-4" />
                  <p className="text-sm font-semibold uppercase tracking-wide">Resumen financiero</p>
                </div>
                <div className="space-y-2 p-4 text-sm">
                  <div className="flex justify-between"><span className="text-muted-foreground">Subtotal</span><span className="font-medium">{dinero(factura.subtotal)}</span></div>
                  <div className="flex justify-between text-destructive"><span>Descuento</span><span>-{dinero(factura.descuento)}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Impuestos</span><span>{dinero(factura.iva15 + factura.iva5)}</span></div>
                  <div className="mt-2 flex items-center justify-between rounded-xl bg-primary px-4 py-3 text-primary-foreground">
                    <span className="text-xs uppercase tracking-wide">Total</span>
                    <span className="text-xl font-semibold">{dinero(factura.total)}</span>
                  </div>
                </div>
              </section>
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <SeccionMovimientos titulo="SALIDA DE INVENTARIO" movimientos={factura.salidaInventario} cliente={nombreCliente(factura)} />
              <SeccionMovimientos titulo="REVERSO DE INVENTARIO" movimientos={factura.reversoInventario} cliente={nombreCliente(factura)} />
            </div>

            <SeccionCuentasCobrar facturaId={factura.id} cuentas={factura.cuentasPorCobrar} generadasEn={factura.cuentasCobrarGeneradasEn} />

            <section className="space-y-3 rounded-2xl border p-4 text-sm">
              <p className="font-semibold uppercase">COBROS APLICADOS</p>
              {factura.cobrosAplicados && factura.cobrosAplicados.length > 0 ? (
                <PagosAplicadosTable
                  pagos={factura.cobrosAplicados.map(
                    (cobro: CobroFactura): PagoAplicadoFila => ({
                      clave: `${cobro.cuotaId}-${cobro.cobroId}-${cobro.numero}`,
                      numero: cobro.referencia,
                      fecha: cobro.fecha,
                      cuota: cobro.numeroCuota,
                      monto: cobro.monto,
                      estado: cobro.estado,
                      pagoId: cobro.cobroId,
                    }),
                  )}
                  rutaBase="/cobros"
                />
              ) : (
                <p className="uppercase text-muted-foreground">SIN COBROS APLICADOS.</p>
              )}
            </section>

            <section className="space-y-2 rounded-2xl border p-4 text-sm uppercase">
              <p className="font-semibold">ANULACIÓN</p>
              {factura.anulacion ? (
                <>
                  <p><span className="text-muted-foreground">MOTIVO:</span> {factura.anulacion.motivo}</p>
                  <p><span className="text-muted-foreground">FECHA:</span> {formatearFechaHora(factura.anulacion.anuladoEn) || "—"}</p>
                  <p><span className="text-muted-foreground">USUARIO:</span> {factura.anulacion.anuladoPorNombre ?? "—"}</p>
                </>
              ) : (
                <p className="text-muted-foreground">NO ANULADA.</p>
              )}
            </section>
          </div>
        </div>
      </div>
    </Portal>
    {factura.clienteId !== null ? (
      <NuevoCobroModal
        abierto={cobrarAbierto}
        onCerrar={() => setCobrarAbierto(false)}
        onCobrado={() => void onCobrado?.(factura)}
        clienteInicial={{
          id: factura.clienteId,
          nombre: nombreCliente(factura),
          identificacion: factura.clienteIdentificacion ?? "",
        }}
        cuotasIniciales={(factura.cuentasPorCobrar?.cuotas ?? [])
          .filter((cuota) => cuota.saldo > 0 && cuota.estado !== "PAGADA" && cuota.estado !== "ANULADA")
          .map((cuota) => cuota.id)}
      />
    ) : null}
    </>
  );
}
