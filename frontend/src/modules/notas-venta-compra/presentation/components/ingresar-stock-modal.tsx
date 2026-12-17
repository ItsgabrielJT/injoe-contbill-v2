"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { InfoPanel } from "@/shared/components/info-panel";
import { SimpleSelect } from "@/shared/components/simple-select";
import { formatearNumero } from "@/shared/lib/formato";
import type { DetalleNota, LineaIngresoNota } from "../../domain/entities";
import { NOTAS_KEY } from "../../domain/query-keys";
import { notasVentaCompraApi } from "../../infrastructure/notas-venta-compra-api";

interface IngresarStockModalProps {
  abierto: boolean;
  onCerrar: () => void;
  detalle: DetalleNota;
  guardando: boolean;
  onConfirmar: (lineas: LineaIngresoNota[]) => void;
}

/**
 * Modal PRODUCTOS: ingresa al stock los productos de una nota procesada, directo a bodega.
 * Solo aparecen ítems de producto que todavía no tienen movimiento de inventario.
 */
export function IngresarStockModal({ abierto, onCerrar, detalle, guardando, onConfirmar }: Readonly<IngresarStockModalProps>) {
  const pendientes = useMemo(
    () => detalle.items.filter((item) => item.id !== null && item.productoId !== null && item.movimientoInventarioId === null),
    [detalle.items],
  );

  const [bodegas, setBodegas] = useState<Record<number, number | null>>(() =>
    Object.fromEntries(pendientes.map((item) => [item.id as number, item.bodegaId ?? detalle.bodega?.id ?? null])),
  );

  const catalogoBodegas = useQuery({
    queryKey: [NOTAS_KEY, "catalogo", "bodegas"],
    queryFn: () => notasVentaCompraApi.listarBodegas(),
    enabled: abierto,
  });

  const faltanBodegas = pendientes.some((item) => bodegas[item.id as number] == null);

  function confirmar() {
    const lineas: LineaIngresoNota[] = pendientes.map((item) => ({
      itemId: item.id as number,
      bodegaId: bodegas[item.id as number] as number,
    }));
    onConfirmar(lineas);
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) onCerrar();
      }}
      title={`PRODUCTOS DE LA NOTA ${detalle.numeroNota}`}
      description="INGRESO DIRECTO A BODEGA DE LOS PRODUCTOS DE LA NOTA."
      size="lg"
      footer={
        <>
          <AppButton variant="outline" onClick={onCerrar} disabled={guardando}>
            CANCELAR
          </AppButton>
          <AppButton onClick={confirmar} loading={guardando} disabled={pendientes.length === 0 || faltanBodegas}>
            INGRESAR AL STOCK
          </AppButton>
        </>
      }
    >
      {pendientes.length === 0 ? (
        <InfoPanel title="SIN PRODUCTOS PENDIENTES" tone="info">
          NO HAY PRODUCTOS PENDIENTES DE INGRESO. LOS SERVICIOS NO AFECTAN EL INVENTARIO.
        </InfoPanel>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-2 py-2 font-semibold">PRODUCTO</th>
                <th className="px-2 py-2 text-right font-semibold">CANTIDAD</th>
                <th className="px-2 py-2 font-semibold">BODEGA</th>
              </tr>
            </thead>
            <tbody>
              {pendientes.map((item) => (
                <tr key={item.id ?? item.descripcion} className="border-b border-border/60">
                  <td className="px-2 py-2">{item.descripcion}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatearNumero(item.cantidad)}</td>
                  <td className="px-2 py-2 min-w-48">
                    <SimpleSelect
                      id={`ingreso-nota-bodega-${item.id}`}
                      options={(catalogoBodegas.data ?? []).map((bodega) => ({ value: bodega.id, label: bodega.nombre }))}
                      value={bodegas[item.id as number] ?? null}
                      placeholder="SELECCIONE BODEGA"
                      onChange={(valor) => setBodegas((actual) => ({ ...actual, [item.id as number]: valor }))}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppModal>
  );
}
