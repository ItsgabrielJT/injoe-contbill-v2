"use client";

import { Banknote, PencilIcon, ReceiptIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { SectionCard } from "@/shared/components/section-card";
import { PagosAplicadosTable, type PagoAplicadoFila } from "@/shared/components/pagos-aplicados-table";
import { formatearDinero, formatearFecha, formatearFechaHora } from "@/shared/lib/formato";
import type { DocumentoCxp, DocumentoRefCxp } from "../../domain/entities";
import { campoCambioLabel, carteraInfo, estadoInfo, tipoDocumentoLabel } from "../../domain/status";
import { useDocumentoCxp } from "../hooks/use-cuentas-por-pagar";
import { EditarCronogramaModal } from "./editar-cronograma-modal";
import { NuevoPagoModal } from "@/modules/pagos/presentation/components/nuevo-pago-modal";

const TEXTO_VACIO = "—";

function Dato({ etiqueta, valor }: Readonly<{ etiqueta: string; valor: string }>) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{etiqueta}</dt>
      <dd className="text-sm font-medium break-words">{valor}</dd>
    </div>
  );
}

interface DocumentoCxpDrawerProps {
  documento: DocumentoRefCxp | null;
  onCerrar: () => void;
}

/** Drawer del documento de cartera: cabecera, cuotas, PAGOS APLICADOS e historial de cambios del cronograma. */
export function DocumentoCxpDrawer({ documento, onCerrar }: Readonly<DocumentoCxpDrawerProps>) {
  const consulta = useDocumentoCxp(documento);
  const [editarAbierto, setEditarAbierto] = useState(false);
  const [pagarAbierto, setPagarAbierto] = useState(false);
  const datos: DocumentoCxp | undefined = consulta.data;
  const titulo = datos ? `${tipoDocumentoLabel(datos.cabecera.tipoDocumento)} ${datos.cabecera.numeroDocumento}` : "DOCUMENTO";
  /** Cuotas con saldo que aún se pueden pagar (no anuladas ni pagadas). */
  const cuotasPagables = datos ? datos.cuotas.filter((cuota) => cuota.saldo > 0 && cuota.estadoCuota !== "ANULADA" && cuota.estadoCuota !== "PAGADA") : [];

  return (
    <AppDrawer open={documento !== null} onOpenChange={(siguiente) => (siguiente ? undefined : onCerrar())} title={titulo} description="CUENTAS POR PAGAR" width="xl">
      {consulta.isPending && documento !== null ? <p className="text-sm text-muted-foreground">CARGANDO DOCUMENTO…</p> : null}
      {consulta.isError ? <p className="text-sm text-destructive">NO SE PUDO CARGAR EL DOCUMENTO.</p> : null}
      {datos && documento ? (
        <div className="flex flex-col gap-4 uppercase">
          <div className="flex flex-wrap items-center gap-2">
            <DocumentStatusChip tone={estadoInfo(datos.kpis.estadoCartera).tone} label={estadoInfo(datos.kpis.estadoCartera).label} />
            {datos.editable ? (
              <AppButton size="sm" variant="outline" leftIcon={<PencilIcon className="h-4 w-4" />} onClick={() => setEditarAbierto(true)}>
                EDITAR CRONOGRAMA
              </AppButton>
            ) : null}
            {cuotasPagables.length > 0 ? (
              <AppButton size="sm" leftIcon={<Banknote className="h-4 w-4" />} onClick={() => setPagarAbierto(true)}>
                PAGAR
              </AppButton>
            ) : null}
            {datos.cabecera.tipoDocumento === "COM" ? (
              <Link href={`/compras?compra=${datos.cabecera.documentoId}`} className="inline-flex h-8 items-center gap-2 rounded-md border border-border px-3 text-sm font-medium hover:bg-muted">
                <ReceiptIcon className="h-4 w-4" />
                VER COMPRA
              </Link>
            ) : null}
            {datos.cabecera.tipoDocumento === "NVC" ? (
              <Link href={`/notas-venta-compra?nota=${datos.cabecera.documentoId}`} className="inline-flex h-8 items-center gap-2 rounded-md border border-border px-3 text-sm font-medium hover:bg-muted">
                <ReceiptIcon className="h-4 w-4" />
                VER DOCUMENTO
              </Link>
            ) : null}
          </div>

          <SectionCard dense title="DATOS DEL DOCUMENTO">
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Dato etiqueta="PROVEEDOR" valor={`${datos.cabecera.proveedor.nombre} · ${datos.cabecera.proveedor.identificacion}`} />
              <Dato etiqueta="FECHA EMISIÓN" valor={formatearFecha(datos.cabecera.fechaEmision) || TEXTO_VACIO} />
              <Dato etiqueta="FECHA VENCIMIENTO" valor={formatearFecha(datos.cabecera.fechaVencimiento) || TEXTO_VACIO} />
              <Dato etiqueta="TIPO CRÉDITO" valor={datos.cabecera.tipoCredito ?? "CONTADO"} />
              <Dato etiqueta="PERIODICIDAD" valor={datos.cabecera.periodicidad ?? TEXTO_VACIO} />
              <Dato etiqueta="TOTAL DOCTO" valor={formatearDinero(datos.cabecera.total)} />
            </dl>
            <dl className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Dato etiqueta="CUOTAS" valor={String(datos.kpis.cuotas)} />
              <Dato etiqueta="VENCIDAS" valor={String(datos.kpis.cuotasVencidas)} />
              <Dato etiqueta="PAGADAS" valor={String(datos.kpis.cuotasPagadas)} />
              <Dato etiqueta="$ PAGADO" valor={formatearDinero(datos.kpis.pagado)} />
              <Dato etiqueta="$ RETENCIÓN" valor={formatearDinero(datos.kpis.retencion)} />
              <Dato etiqueta="$ SALDO" valor={formatearDinero(datos.kpis.saldo)} />
            </dl>
          </SectionCard>

          <SectionCard dense title="CUOTAS">
            {datos.cuotas.length === 0 ? (
              <p className="text-sm text-muted-foreground">SIN CUOTAS.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold"># CUOTA</th>
                      <th className="px-2 py-2 font-semibold">FECHA VENCE</th>
                      <th className="px-2 py-2 font-semibold">CARTERA</th>
                      <th className="px-2 py-2 text-right font-semibold">$ CUOTA</th>
                      <th className="px-2 py-2 text-right font-semibold">$ PAGADO</th>
                      <th className="px-2 py-2 text-right font-semibold">$ RETENCIÓN</th>
                      <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                      <th className="px-2 py-2 font-semibold">ESTADO</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datos.cuotas.map((cuota) => {
                      const cartera = carteraInfo(cuota.cartera);
                      const estado = estadoInfo(cuota.estadoCuota);
                      return (
                        <tr key={cuota.id} className="border-b border-border/60">
                          <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                          <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                          <td className="px-2 py-2"><DocumentStatusChip tone={cartera.tone} label={cartera.label} /></td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.pagado)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.retencion)}</td>
                          <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                          <td className="px-2 py-2"><DocumentStatusChip tone={estado.tone} label={estado.label} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>

          <SectionCard dense title="PAGOS APLICADOS">
            <PagosAplicadosTable
              pagos={datos.pagosAplicados.map(
                (pago): PagoAplicadoFila => ({
                  clave: `${pago.cuotaId}-${pago.referencia}`,
                  numero: pago.referencia,
                  fecha: pago.fecha,
                  cuota: datos.cuotas.find((cuota) => cuota.id === pago.cuotaId)?.numeroCuota ?? null,
                  monto: pago.monto,
                  estado: pago.estado,
                  pagoId: pago.pagoId ?? null,
                  tipo: pago.tipo ?? null,
                }),
              )}
            />
          </SectionCard>

          <SectionCard dense title="HISTORIAL DE CAMBIOS">
            {datos.cambios.length === 0 ? (
              <p className="text-sm text-muted-foreground">SIN CAMBIOS EN EL CRONOGRAMA.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left">
                      <th className="px-2 py-2 font-semibold"># CUOTA</th>
                      <th className="px-2 py-2 font-semibold">CAMPO</th>
                      <th className="px-2 py-2 font-semibold">ANTERIOR</th>
                      <th className="px-2 py-2 font-semibold">NUEVO</th>
                      <th className="px-2 py-2 font-semibold">USUARIO</th>
                      <th className="px-2 py-2 font-semibold">FECHA</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datos.cambios.map((cambio) => (
                      <tr key={cambio.id} className="border-b border-border/60">
                        <td className="px-2 py-2 tabular-nums">{cambio.numeroCuota}</td>
                        <td className="px-2 py-2">{campoCambioLabel(cambio.campo)}</td>
                        <td className="px-2 py-2">{cambio.valorAnterior ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2">{cambio.valorNuevo ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2">{cambio.cambiadoPor ?? TEXTO_VACIO}</td>
                        <td className="px-2 py-2 whitespace-nowrap">{formatearFechaHora(cambio.cambiadoEn)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>

          <EditarCronogramaModal
            abierto={editarAbierto}
            onCerrar={() => setEditarAbierto(false)}
            referencia={documento}
            documento={datos}
          />

          <NuevoPagoModal
            abierto={pagarAbierto}
            onCerrar={() => setPagarAbierto(false)}
            proveedorInicial={{
              id: datos.cabecera.proveedor.id,
              nombre: datos.cabecera.proveedor.nombre,
              identificacion: datos.cabecera.proveedor.identificacion,
            }}
            cuotasIniciales={cuotasPagables.map((cuota) => cuota.id)}
          />
        </div>
      ) : null}
    </AppDrawer>
  );
}
