"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useState } from "react";
import { BanIcon, Check, Coins, Copy, FileTextIcon, Mail, Phone, PencilIcon, RotateCcwIcon, SendIcon, Trash2Icon, User, Warehouse } from "lucide-react";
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
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { PagosAplicadosTable, type PagoAplicadoFila } from "@/shared/components/pagos-aplicados-table";
import { SectionCard } from "@/shared/components/section-card";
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

function CampoNumeroAutorizacion({ numero }: Readonly<{ numero: string }>) {
  const [copiado, setCopiado] = useState(false);

  async function copiar() {
    const ok = await copiarAlPortapapeles(numero);
    if (!ok) return;
    setCopiado(true);
    window.setTimeout(() => setCopiado(false), 2000);
  }

  return (
    <div className="space-y-1.5 rounded-xl border border-primary/25 bg-primary/5 p-3">
      <p className="text-xs font-semibold text-muted-foreground">Número de autorización SRI</p>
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

/** Bloque de salida o reverso de inventario con comprobante, fecha, bodega, usuario y motivo. */
function SeccionMovimientos({
  titulo,
  movimientos,
  cliente,
}: Readonly<{ titulo: string; movimientos: MovimientoFactura[] | undefined; cliente: string }>) {
  return (
    <SectionCard dense title={titulo}>
      {!movimientos || movimientos.length === 0 ? (
        <p className="text-muted-foreground">Sin movimientos.</p>
      ) : (
        <div className="space-y-3">
          {movimientos.map((movimiento) => (
            <div key={movimiento.id} className="space-y-1.5 rounded-lg border border-border/60 p-3">
              <p className="font-medium uppercase">{movimiento.descripcion}</p>
              <p className="text-xs text-muted-foreground">
                {[
                  `Comprobante: ${movimiento.codigo}`,
                  `Fecha: ${formatearFecha(movimiento.fecha) || "—"}`,
                  `Cliente: ${cliente}`,
                  movimiento.bodegaNombre ? `Bodega: ${movimiento.bodegaNombre}` : null,
                  `Usuario: ${movimiento.usuario ?? "—"}`,
                  movimiento.motivo ? `Motivo: ${movimiento.motivo}` : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              <ul className="text-xs">
                {movimiento.lineas.map((linea, indice) => (
                  <li key={`${movimiento.id}-${indice}`}>
                    <span className="uppercase">{linea.producto}</span> · {linea.cantidad.toFixed(2)}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </SectionCard>
  );
}

/** Cuentas por cobrar de la factura: totales, cuotas y enlace a la cartera. */
function SeccionCuentasCobrar({ facturaId, cuentas, generadasEn }: Readonly<{ facturaId: number; cuentas: CuentasPorCobrarFactura | null | undefined; generadasEn: string | null }>) {
  return (
    <SectionCard dense title="Cuentas por cobrar">
      {cuentas ? (
        <div className="space-y-3">
          <dl className="grid gap-2 sm:grid-cols-3">
            <div><dt className="text-xs text-muted-foreground">Total</dt><dd className="font-medium tabular-nums">{dinero(cuentas.total)}</dd></div>
            <div><dt className="text-xs text-muted-foreground">Pagado</dt><dd className="font-medium tabular-nums">{dinero(cuentas.pagado)}</dd></div>
            <div><dt className="text-xs text-muted-foreground">Saldo</dt><dd className="font-medium tabular-nums">{dinero(cuentas.saldo)}</dd></div>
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
                    <td className="px-3 py-2">{cuota.estado}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {generadasEn ? <p className="text-xs text-muted-foreground">Generadas: {formatearFechaHora(generadasEn)}</p> : null}
          <Link href={`/cuentas-por-cobrar?doc=FAC-${facturaId}`} className="inline-block font-medium text-primary underline-offset-4 hover:underline">
            Ver en cuentas por cobrar
          </Link>
        </div>
      ) : (
        <p className="text-muted-foreground">Sin cuentas por cobrar.</p>
      )}
    </SectionCard>
  );
}

function Dato({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: ReactNode }>) {
  return (
    <div className="flex justify-between gap-3">
      <span className="text-muted-foreground">{etiqueta}</span>
      <span className="text-right">{valor}</span>
    </div>
  );
}

export interface FacturaDetailDrawerProps {
  factura: Factura | null;
  enviandoId: number | null;
  onClose: () => void;
  onDescargarPdf: (factura: Factura) => void;
  onEditar: (factura: Factura) => void;
  onEnviar: (factura: Factura) => void;
  onEliminar: (factura: Factura) => void;
  onCancelar: (factura: Factura) => void;
  /** Reintenta salida de inventario y CxC. Si lanza error, el drawer lo muestra. */
  onReintentar?: (factura: Factura) => Promise<void>;
  /** Tras registrar un cobro desde el detalle: el padre recarga la factura. */
  onCobrado?: (factura: Factura) => Promise<void>;
}

/** Drawer de detalle de factura: acciones (PDF, editar, enviar, eliminar, cancelar, cobrar) y trazabilidad. */
export function FacturaDetailDrawer({
  factura,
  enviandoId,
  onClose,
  onDescargarPdf,
  onEditar,
  onEnviar,
  onEliminar,
  onCancelar,
  onReintentar,
  onCobrado,
}: Readonly<FacturaDetailDrawerProps>) {
  const [reintentando, setReintentando] = useState(false);
  const [errorReintento, setErrorReintento] = useState<string | null>(null);
  const [cobrarAbierto, setCobrarAbierto] = useState(false);

  async function reintentar(actual: Factura) {
    if (!onReintentar) return;
    setReintentando(true);
    setErrorReintento(null);
    try {
      await onReintentar(actual);
    } catch (err) {
      setErrorReintento(err instanceof ApiError ? err.message : "No se pudo reintentar la operación");
    } finally {
      setReintentando(false);
    }
  }

  const abierto = factura !== null;
  const cliente = factura ? nombreCliente(factura) : "";
  const ambiente = factura && (factura.claveAcceso || factura.xmlContent)
    ? codigoAmbienteSri(factura.claveAcceso, factura.xmlContent)
    : null;
  const numeroAutorizacion = factura ? numeroAutorizacionSri(factura) : null;
  const puedeCobrar = Boolean(
    factura &&
      factura.cuentasPorCobrar !== null &&
      factura.cuentasPorCobrar !== undefined &&
      factura.cuentasPorCobrar.saldo > 0 &&
      factura.estado !== "CANCELADA" &&
      factura.clienteId !== null,
  );
  const borrador = factura?.estado === "BORRADOR";
  const editable = factura?.estado === "BORRADOR" || factura?.estado === "RECHAZADA";
  const reenviable = factura?.estado === "RECHAZADA" || factura?.estado === "PENDIENTE_AUTORIZACION";
  const cancelable = factura ? factura.estado !== "CANCELADA" && factura.estado !== "ENVIADA" : false;
  const enviando = factura ? enviandoId === factura.id : false;

  return (
    <>
      <AppDrawer
        open={abierto}
        onOpenChange={(siguiente) => {
          if (!siguiente) onClose();
        }}
        title={factura ? `Factura ${factura.numero}`.toUpperCase() : "Factura"}
        description={factura ? cliente.toUpperCase() : undefined}
        width="xl"
      >
        {factura ? (
          <div className="flex flex-col gap-5">
            <div className="flex flex-wrap items-center gap-2">
              <ChipEstado estado={factura.estado} enviando={enviando} />
              <AppButton size="sm" variant="outline" leftIcon={<FileTextIcon className="h-4 w-4" />} onClick={() => onDescargarPdf(factura)}>
                PDF
              </AppButton>
              {editable ? (
                <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => onEditar(factura)}>
                  Editar
                </AppButton>
              ) : null}
              {borrador || reenviable ? (
                <AppButton size="sm" variant="outline" loading={enviando} leftIcon={<SendIcon className="h-4 w-4" />} onClick={() => onEnviar(factura)}>
                  {borrador ? "Enviar al SRI" : "Reenviar"}
                </AppButton>
              ) : null}
              {borrador ? (
                <AppButton size="sm" variant="outline" disabled={enviando} leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={() => onEliminar(factura)}>
                  Eliminar
                </AppButton>
              ) : null}
              {cancelable ? (
                <AppButton size="sm" variant="danger" leftIcon={<BanIcon className="h-4 w-4" />} onClick={() => onCancelar(factura)}>
                  Cancelar factura
                </AppButton>
              ) : null}
              {puedeCobrar ? (
                <AppButton size="sm" leftIcon={<Coins className="h-4 w-4" />} onClick={() => setCobrarAbierto(true)}>
                  Cobrar
                </AppButton>
              ) : null}
            </div>

            {factura.errorInventario || factura.errorCuentasCobrar || factura.reintentarAutomaticos ? (
              <section className="space-y-2 rounded-2xl border border-destructive/40 bg-destructive/5 p-4 text-sm">
                <p className="font-semibold text-destructive">Una operación automática no se completó</p>
                {factura.errorInventario ? <p><span className="font-medium">Inventario:</span> {factura.errorInventario}</p> : null}
                {factura.errorCuentasCobrar ? <p><span className="font-medium">Cuentas por cobrar:</span> {factura.errorCuentasCobrar}</p> : null}
                {errorReintento ? <p className="text-destructive">{errorReintento}</p> : null}
                {onReintentar ? (
                  <AppButton size="sm" variant="outline" loading={reintentando} leftIcon={<RotateCcwIcon className="h-4 w-4" />} onClick={() => void reintentar(factura)}>
                    Reintentar
                  </AppButton>
                ) : null}
              </section>
            ) : null}

            <div className="grid gap-5 xl:grid-cols-[280px_minmax(0,1fr)]">
              <div className="space-y-4">
                <section className="rounded-2xl border-2 border-primary/30 bg-primary/10 p-4">
                  <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-primary"><User className="h-4 w-4" /> Cliente</p>
                  <p className="text-lg font-bold leading-tight uppercase">{cliente}</p>
                  <p className="mt-2 text-sm text-muted-foreground">ID: {factura.tipoReceptor === "consumidor_final" ? "9999999999999" : factura.clienteIdentificacion || "—"}</p>
                  <div className="mt-3 space-y-1.5 text-sm">
                    <p className="flex items-center gap-2 normal-case"><Mail className="h-3.5 w-3.5 text-muted-foreground" /> {factura.clienteCorreo || "Sin correo"}</p>
                    <p className="flex items-center gap-2"><Phone className="h-3.5 w-3.5 text-muted-foreground" /> {factura.clienteTelefono || "Sin teléfono"}</p>
                  </div>
                </section>
                <SectionCard dense title="Detalle de pago">
                  <div className="space-y-2 text-sm">
                    <Dato etiqueta="Forma de pago" valor={factura.formaPagoNombre || "—"} />
                    <Dato etiqueta="Emisión" valor={factura.fechaEmision} />
                    <Dato etiqueta="Vencimiento" valor={factura.fechaVencimiento || "—"} />
                    {factura.fechaAutorizacion ? <Dato etiqueta="Fecha de autorización" valor={factura.fechaAutorizacion.slice(0, 10)} /> : null}
                    {ambiente ? <Dato etiqueta="Ambiente SRI" valor={`${etiquetaAmbienteSri(ambiente)} (${ambiente})`} /> : null}
                    {numeroAutorizacion ? <CampoNumeroAutorizacion numero={numeroAutorizacion} /> : null}
                  </div>
                </SectionCard>
              </div>

              <div className="overflow-hidden rounded-2xl border">
                <div className="border-b px-4 py-3 text-sm font-semibold">Ítems de la factura</div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] text-sm">
                    <thead className="bg-muted/40 text-xs uppercase text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 text-left">CÓDIGO</th>
                        <th className="px-3 py-2 text-left">DESCRIPCIÓN</th>
                        <th className="px-3 py-2 text-left">BODEGA</th>
                        <th className="px-3 py-2 text-right">CANTIDAD</th>
                        <th className="px-3 py-2 text-right">P. UNITARIO</th>
                        <th className="px-3 py-2 text-right">DESC.</th>
                        <th className="px-3 py-2 text-right">IVA</th>
                        <th className="px-3 py-2 text-right">TOTAL</th>
                      </tr>
                    </thead>
                    <tbody>
                      {factura.items.map((item) => (
                        <tr key={item.id} className="border-t">
                          <td className="px-3 py-2 font-mono text-xs uppercase">{item.codigo || "—"}</td>
                          <td className="px-3 py-2 uppercase">{item.descripcion}</td>
                          <td className="px-3 py-2">
                            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                              {item.productoId && item.aplicaInventario ? <Warehouse className="h-3.5 w-3.5" /> : null}
                              {item.productoId
                                ? item.aplicaInventario
                                  ? <span className="uppercase">{item.bodegaNombre || "Sin bodega"}</span>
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
              <SectionCard dense title="Desglose de impuestos">
                <div className="space-y-2 text-sm">
                  <Dato etiqueta="Subtotal 15%" valor={dinero(factura.subtotal15)} />
                  <Dato etiqueta="Subtotal 5%" valor={dinero(factura.subtotal5)} />
                  <Dato etiqueta="Subtotal 0%" valor={dinero(factura.subtotal0)} />
                  <Dato etiqueta="No objeto" valor={dinero(factura.subtotalObjeto)} />
                  <Dato etiqueta="Exento" valor={dinero(factura.subtotalExento)} />
                  <Dato etiqueta="IVA 15%" valor={dinero(factura.iva15)} />
                  <Dato etiqueta="IVA 5%" valor={dinero(factura.iva5)} />
                  <Dato etiqueta="IVA 0%" valor={dinero(factura.iva0)} />
                </div>
              </SectionCard>
              <section className="overflow-hidden rounded-2xl border shadow-sm">
                <div className="flex items-center gap-2 bg-primary px-4 py-3 text-primary-foreground">
                  <p className="text-sm font-semibold">Resumen financiero</p>
                </div>
                <div className="space-y-2 p-4 text-sm">
                  <Dato etiqueta="Subtotal" valor={dinero(factura.subtotal)} />
                  <div className="flex justify-between text-destructive"><span>Descuento</span><span>-{dinero(factura.descuento)}</span></div>
                  <Dato etiqueta="Impuestos" valor={dinero(factura.iva15 + factura.iva5)} />
                  <div className="mt-2 flex items-center justify-between rounded-xl bg-primary px-4 py-3 text-primary-foreground">
                    <span className="text-xs tracking-wide">Total</span>
                    <span className="text-xl font-semibold">{dinero(factura.total)}</span>
                  </div>
                </div>
              </section>
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <SeccionMovimientos titulo="Salida de inventario" movimientos={factura.salidaInventario} cliente={cliente} />
              <SeccionMovimientos titulo="Reverso de inventario" movimientos={factura.reversoInventario} cliente={cliente} />
            </div>

            <SeccionCuentasCobrar facturaId={factura.id} cuentas={factura.cuentasPorCobrar} generadasEn={factura.cuentasCobrarGeneradasEn} />

            <SectionCard dense title="Cobros aplicados">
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
                <p className="text-muted-foreground">Sin cobros aplicados.</p>
              )}
            </SectionCard>

            <SectionCard dense title="Anulación">
              {factura.anulacion ? (
                <div className="space-y-1 text-sm">
                  <p><span className="text-muted-foreground">Motivo:</span> <span className="uppercase">{factura.anulacion.motivo}</span></p>
                  <p><span className="text-muted-foreground">Fecha:</span> {formatearFechaHora(factura.anulacion.anuladoEn) || "—"}</p>
                  <p><span className="text-muted-foreground">Usuario:</span> <span className="uppercase">{factura.anulacion.anuladoPorNombre ?? "—"}</span></p>
                </div>
              ) : (
                <p className="text-muted-foreground">No anulada.</p>
              )}
            </SectionCard>
          </div>
        ) : null}
      </AppDrawer>

      {factura && factura.clienteId !== null ? (
        <NuevoCobroModal
          abierto={cobrarAbierto}
          onCerrar={() => setCobrarAbierto(false)}
          onCobrado={() => void onCobrado?.(factura)}
          clienteInicial={{
            id: factura.clienteId,
            nombre: cliente,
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
