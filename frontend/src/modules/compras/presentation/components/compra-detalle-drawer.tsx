"use client";

import type { ReactNode } from "react";
import { BanIcon, Banknote, CheckIcon, FileTextIcon, PackageIcon, PencilIcon, ReceiptIcon, Trash2Icon, WalletIcon } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { AuditSection } from "@/shared/components/audit-section";
import { PagosAplicadosTable, type PagoAplicadoFila } from "@/shared/components/pagos-aplicados-table";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { SectionCard } from "@/shared/components/section-card";
import { formatearDinero, formatearFecha, formatearFechaHora, formatearNumero } from "@/shared/lib/formato";
import { isApiError } from "@/shared/infrastructure/http/http-error";
import type { DetalleCompra } from "../../domain/entities";
import { estadoCompraInfo, estadoCuotaInfo, tipoImpuestoLabel } from "../../domain/status";
import { comprasApi } from "../../infrastructure/compras-api";
import { formatearCantidad, formatearPrecioUnitario } from "../format";
import { aFormatoOracion } from "@/shared/lib/formato";

const TEXTO_VACIO = "—";

interface CompraDetalleDrawerProps {
  abierto: boolean;
  onCerrar: () => void;
  cargando: boolean;
  error: string | null;
  detalle: DetalleCompra | undefined;
  onEditar: () => void;
  onProcesar: () => void;
  onIngresarStock: () => void;
  onAnular: () => void;
  onEliminar: () => void;
  onEditarDetalles: () => void;
  onPagar: () => void;
  onNotaCredito: () => void;
}

/** Convierte una fila de pagos aplicados del backend de compras (snake_case) en fila de la tabla común. */
function pagoDeCompra(pago: Record<string, unknown>, indice: number): PagoAplicadoFila {
  const texto = (valor: unknown): string | null => (typeof valor === "string" ? valor : typeof valor === "number" ? String(valor) : null);
  const numero = (valor: unknown): number | null => {
    if (typeof valor === "number") return valor;
    if (typeof valor === "string" && valor.trim() !== "" && Number.isFinite(Number(valor))) return Number(valor);
    return null;
  };
  return {
    clave: texto(pago.id) ?? String(indice),
    numero: texto(pago.referencia) ?? texto(pago.numero) ?? "",
    fecha: texto(pago.fecha),
    cuota: numero(pago.numero_cuota),
    monto: numero(pago.monto) ?? 0,
    estado: texto(pago.estado) ?? "",
    pagoId: numero(pago.pago_id),
    tipo: texto(pago.tipo),
  };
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

/** Línea de trazabilidad que devuelve el backend (tipo, comprobante, fecha, usuario, proveedor, motivo). */
function LineaTrazabilidad({ texto, motivo }: Readonly<{ texto: string; motivo?: string | null }>) {
  return (
    <div className="flex flex-col gap-1 text-sm">
      <span className="font-medium break-words">{texto}</span>
      {motivo ? <span className="text-muted-foreground">{`Motivo: ${motivo}`}</span> : null}
    </div>
  );
}

/** Drawer de detalle de compra: cabecera, botones de acción y secciones de trazabilidad. */
export function CompraDetalleDrawer({
  abierto,
  onCerrar,
  cargando,
  error,
  detalle,
  onEditar,
  onProcesar,
  onIngresarStock,
  onAnular,
  onEliminar,
  onEditarDetalles,
  onPagar,
  onNotaCredito,
}: Readonly<CompraDetalleDrawerProps>) {
  const titulo = detalle ? `Compra ${detalle.numeroDocumento}` : "COMPRA";

  async function descargar(accion: () => Promise<void>) {
    try {
      await accion();
    } catch (fallo) {
      toast.error(isApiError(fallo) ? aFormatoOracion(fallo.message) : "No se pudo generar el PDF");
    }
  }

  const movimientosIngreso = detalle?.movimientos.filter((m) => !m.esReverso) ?? [];
  const movimientosReverso = detalle?.movimientos.filter((m) => m.esReverso) ?? [];
  const pagado = detalle?.cuotas.reduce((suma, cuota) => suma + cuota.pagado, 0) ?? 0;
  const saldo = detalle?.cuotas.reduce((suma, cuota) => suma + cuota.saldo, 0) ?? 0;
  const retenido = detalle?.retenciones.reduce((suma, ret) => suma + ret.valorRetenido, 0) ?? 0;
  const estado = detalle ? estadoCompraInfo(detalle.estado) : null;
  /** La columna DEVUELTO aparece solo si el detalle trae cantidad devuelta por ítem. */
  const mostrarDevuelto = detalle?.items.some((item) => item.cantidadDevuelta !== undefined && item.cantidadDevuelta !== null) ?? false;

  return (
    <AppDrawer open={abierto} onOpenChange={(siguiente) => (siguiente ? undefined : onCerrar())} title={titulo} description="Detalle de compra" width="xl">
      {cargando ? <p className="text-sm text-muted-foreground">Cargando compra…</p> : null}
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
            {detalle.banderas.puedeIngresarStock ? (
              <AppButton size="sm" variant="outline" leftIcon={<PackageIcon className="h-4 w-4" />} onClick={onIngresarStock}>
                Productos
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
            {detalle.estado === "PROCESADA" ? (
              <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={onEditarDetalles}>
                Editar detalles
              </AppButton>
            ) : null}
            {detalle.estado === "PROCESADA" ? (
              <AppButton size="sm" variant="outline" onClick={onNotaCredito}>
                Nota de crédito
              </AppButton>
            ) : null}
            {detalle.estado === "PROCESADA" && saldo > 0 ? (
              <AppButton size="sm" leftIcon={<Banknote className="h-4 w-4" />} onClick={onPagar}>
                Pagar
              </AppButton>
            ) : null}
            {detalle.banderas.puedeEliminar ? (
              <AppButton size="sm" variant="danger" leftIcon={<Trash2Icon className="h-4 w-4" />} onClick={onEliminar}>
                Eliminar
              </AppButton>
            ) : null}
            <AppButton size="sm" variant="outline" leftIcon={<FileTextIcon className="h-4 w-4" />} onClick={() => void descargar(() => comprasApi.descargarPdf(detalle.id))}>
              PDF
            </AppButton>
            {detalle.retenciones.length > 0 ? (
              <AppButton size="sm" variant="outline" leftIcon={<ReceiptIcon className="h-4 w-4" />} onClick={() => void descargar(() => comprasApi.descargarPdfRetencion(detalle.id))}>
                PDF retención
              </AppButton>
            ) : null}
            {detalle.cuotas.length > 0 ? (
              <Link
                href={`/cuentas-por-pagar?doc=COM-${detalle.id}`}
                className="inline-flex h-8 items-center gap-2 rounded-md border border-border px-3 text-sm font-medium hover:bg-muted"
              >
                <WalletIcon className="h-4 w-4" />
                Ver cuentas por pagar
              </Link>
            ) : null}
          </div>

          <SectionCard dense title="Datos de la compra">
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Dato etiqueta="Proveedor" valor={`${detalle.proveedor.nombre} · ${detalle.proveedor.identificacion}`} />
              <Dato etiqueta="Fecha emisión" valor={formatearFecha(detalle.fechaEmision) || TEXTO_VACIO} />
              <Dato etiqueta="Fecha vencimiento" valor={formatearFecha(detalle.fechaVencimiento) || TEXTO_VACIO} />
              <Dato etiqueta="Fecha de pago" valor={formatearFecha(detalle.fechaPago) || TEXTO_VACIO} />
              <Dato etiqueta="Núm. autorización" valor={detalle.numeroAutorizacion || TEXTO_VACIO} />
              <Dato etiqueta="Fecha autoriza SRI" valor={formatearFechaHora(detalle.fechaAutorizacionSri) || TEXTO_VACIO} />
              <Dato etiqueta="Tipo compra" valor={detalle.sustento ? `${detalle.sustento.codigo} · ${detalle.sustento.descripcion}` : TEXTO_VACIO} />
              <Dato etiqueta="Tipo crédito" valor={detalle.tipoCredito?.nombre ?? "CONTADO"} />
              <Dato etiqueta="Bodega" valor={detalle.bodega?.nombre ?? TEXTO_VACIO} />
              <Dato etiqueta="Forma de pago" valor={detalle.formaPago?.nombre ?? TEXTO_VACIO} />
              <Dato etiqueta="Notas" valor={detalle.notas ?? TEXTO_VACIO} />
              <Dato etiqueta="Términos" valor={detalle.terminos ?? TEXTO_VACIO} />
            </dl>
            <dl className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Dato etiqueta="Subtotal" valor={formatearDinero(detalle.totales.subtotal)} />
              <Dato
                etiqueta="I.V.A. (%)"
                valor={detalle.porcentajeEtiqueta ? `${formatearDinero(detalle.totales.iva)} (${detalle.porcentajeEtiqueta})` : formatearDinero(detalle.totales.iva)}
              />
              <Dato etiqueta="Total" valor={formatearDinero(detalle.totales.total)} />
              <Dato etiqueta="Pagado" valor={formatearDinero(pagado)} />
              <Dato etiqueta="Retención" valor={formatearDinero(retenido)} />
              <Dato etiqueta="Saldo" valor={formatearDinero(saldo)} />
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
                      <th className="px-2 py-2 font-semibold">CÓDIGO</th>
                      <th className="px-2 py-2 font-semibold">DESCRIPCIÓN</th>
                      <th className="px-2 py-2 text-right font-semibold">CANTIDAD</th>
                      {mostrarDevuelto ? <th className="px-2 py-2 text-right font-semibold">DEVUELTO</th> : null}
                      <th className="px-2 py-2 text-right font-semibold">PRECIO</th>
                      <th className="px-2 py-2 font-semibold">IMPUESTO</th>
                      <th className="px-2 py-2 text-right font-semibold">TOTAL</th>
                      <th className="px-2 py-2 font-semibold">INVENTARIO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.items.map((item) => (
                      <tr key={item.id ?? `${item.descripcion}-${item.cantidad}`} className="border-b border-border/60">
                        <td className="px-2 py-2 whitespace-nowrap">{item.codigo ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2">{item.descripcion}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearCantidad(item.cantidad)}</td>
                        {mostrarDevuelto ? (
                          <td className="px-2 py-2 text-right tabular-nums">{formatearCantidad(item.cantidadDevuelta ?? 0)}</td>
                        ) : null}
                        <td className="px-2 py-2 text-right tabular-nums">{formatearPrecioUnitario(item.precioUnitario)}</td>
                        <td className="px-2 py-2 whitespace-nowrap">{tipoImpuestoLabel(item.tipoImpuesto)}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(item.total)}</td>
                        <td className="px-2 py-2 whitespace-nowrap">
                          {item.movimientoInventarioId !== null ? `Ingresado ${formatearFechaHora(item.inventarioIngresadoEn)}` : item.productoId !== null ? "PENDIENTE" : "No inventariable"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Seccion>

          <Seccion titulo="Ingreso de inventario">
            {movimientosIngreso.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin ingresos de inventario.</p>
            ) : (
              <div className="flex flex-col gap-3">
                {movimientosIngreso.map((movimiento) => (
                  <LineaTrazabilidad key={movimiento.id} texto={`${movimiento.descripcion} · BODEGA: ${movimiento.bodegaNombre ?? TEXTO_VACIO}`} />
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
                  <LineaTrazabilidad key={movimiento.id} texto={`${movimiento.descripcion} · BODEGA: ${movimiento.bodegaNombre ?? TEXTO_VACIO}`} motivo={movimiento.motivo} />
                ))}
              </div>
            )}
          </Seccion>

          <Seccion titulo="Cuentas por pagar">
            {detalle.cuotas.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin cuotas. las cuotas se crean al procesar.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold"># CUOTA</th>
                      <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                      <th className="px-2 py-2 text-right font-semibold">$ CUOTA</th>
                      <th className="px-2 py-2 text-right font-semibold">$ RETENCIÓN</th>
                      <th className="px-2 py-2 text-right font-semibold">$ PAGADO</th>
                      <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                      <th className="px-2 py-2 font-semibold">ESTADO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.cuotas.map((cuota) => {
                      const info = estadoCuotaInfo(cuota.estado);
                      return (
                        <tr key={cuota.id} className="border-b border-border/60">
                          <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                          <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.retencion)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.pagado)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                          <td className="px-2 py-2"><DocumentStatusChip tone={info.tone} label={info.label} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Seccion>

          <Seccion titulo="Pagos aplicados">
            <PagosAplicadosTable pagos={detalle.pagosAplicados.map(pagoDeCompra)} />
          </Seccion>

          <Seccion titulo="Retenciones">
            {detalle.retenciones.length === 0 ? (
              <p className="text-sm text-muted-foreground">Sin retenciones.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold">TIPO</th>
                      <th className="px-2 py-2 font-semibold">CÓDIGO SRI</th>
                      <th className="px-2 py-2 font-semibold">NOMBRE</th>
                      <th className="px-2 py-2 text-right font-semibold">BASE</th>
                      <th className="px-2 py-2 text-right font-semibold">%</th>
                      <th className="px-2 py-2 text-right font-semibold">VALOR</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detalle.retenciones.map((ret) => (
                      <tr key={ret.tipoRetencionId} className="border-b border-border/60">
                        <td className="px-2 py-2">{ret.tipo ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2">{ret.codigoSri ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2">{ret.nombre ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(ret.baseImponible)}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(ret.porcentaje)}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(ret.valorRetenido)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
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
              <p className="text-sm text-muted-foreground">La compra no está anulada.</p>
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
