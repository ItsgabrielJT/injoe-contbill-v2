"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { Input } from "@/shared/components/ui/input";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { listarTodasLasPaginas } from "@/shared/lib/listar-todas-las-paginas";
import { cargarLogoEmpresa } from "@/shared/lib/logo-empresa";
import { BuscadorMultiple } from "@/modules/inventario/presentation/components/buscador-select";
import {
  etiquetaImpuesto,
  etiquetaMovimiento,
  formatoCantidad,
  formatoFecha,
  formatoPrecio,
  type Bodega,
  type Producto,
  type ProductoReporte,
} from "@/modules/inventario/domain/entities";
import { descargarElementoComoPdf } from "@/modules/inventario/infrastructure/descargar-pdf";
import { listarProductos, reporteProductos } from "@/modules/inventario/infrastructure/inventario-api";

interface ReporteProductosModalProps {
  abierto: boolean;
  onCerrar: () => void;
  token: string;
  puntoNombre?: string;
  bodegas: Bodega[];
  onError: (mensaje: string) => void;
}

/** Reporte de PRODUCTOS y kardex con filtros, paginación propia y descarga en PDF. */
export function ReporteProductosModal({ abierto, onCerrar, token, puntoNombre, bodegas, onError }: Readonly<ReporteProductosModalProps>) {
  const [reporte, setReporte] = useState<ProductoReporte[]>([]);
  const [reporteTotal, setReporteTotal] = useState(0);
  const [reportePage, setReportePage] = useState(0);
  const [reportePageSize, setReportePageSize] = useState(5);
  const [reporteProductoIds, setReporteProductoIds] = useState<number[]>([]);
  const [reporteBodegaIds, setReporteBodegaIds] = useState<number[]>([]);
  const [reporteDesde, setReporteDesde] = useState("");
  const [reporteHasta, setReporteHasta] = useState("");
  const [reporteCargando, setReporteCargando] = useState(false);
  const [catalogoProductos, setCatalogoProductos] = useState<Producto[]>([]);
  const [exportando, setExportando] = useState(false);
  const [logoEmpresa, setLogoEmpresa] = useState<string | null>(null);
  const reporteRef = useRef<HTMLDivElement>(null);
  // Ref para que un callback de error inline no dispare recargas del reporte en cada render.
  const onErrorRef = useRef(onError);
  useEffect(() => {
    onErrorRef.current = onError;
  }, [onError]);

  useEffect(() => {
    if (!abierto || !token) return;
    void listarTodasLasPaginas((page, size) => listarProductos(token, { page, size })).then(setCatalogoProductos);
    void cargarLogoEmpresa(token).then(setLogoEmpresa);
  }, [abierto, token]);

  const cargarReporte = useCallback(async () => {
    if (!token || !abierto) return;
    setReporteCargando(true);
    try {
      const respuesta = await reporteProductos(token, {
        page: reportePage + 1,
        size: reportePageSize,
        producto_ids: reporteProductoIds.length ? reporteProductoIds : undefined,
        bodega_ids: reporteBodegaIds.length ? reporteBodegaIds : undefined,
        fecha_desde: reporteDesde ? new Date(`${reporteDesde}T00:00:00`).toISOString() : undefined,
        fecha_hasta: reporteHasta ? new Date(`${reporteHasta}T23:59:59`).toISOString() : undefined,
      });
      setReporte(respuesta.data);
      setReporteTotal(respuesta.total);
    } catch (err) {
      onErrorRef.current(err instanceof ApiError ? err.message : "No se pudo generar el reporte");
    } finally {
      setReporteCargando(false);
    }
  }, [abierto, reporteBodegaIds, reporteDesde, reporteHasta, reportePage, reportePageSize, reporteProductoIds, token]);

  useEffect(() => {
    void cargarReporte();
  }, [cargarReporte]);

  useEffect(() => {
    setReportePage(0);
  }, [reporteProductoIds, reporteBodegaIds, reporteDesde, reporteHasta]);

  async function descargarPdf() {
    if (!reporteRef.current) return;
    setExportando(true);
    try {
      await descargarElementoComoPdf(reporteRef.current, `productos-${puntoNombre ?? "reporte"}`);
    } catch (err) {
      onErrorRef.current(err instanceof Error ? err.message : "No se pudo generar el PDF");
    } finally {
      setExportando(false);
    }
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(abriendo) => {
        if (!abriendo) onCerrar();
      }}
      size="full"
      title="Reporte de productos"
      footer={
        <>
          <AppButton type="button" variant="outline" onClick={onCerrar}>Cerrar</AppButton>
          <AppButton type="button" disabled={exportando || reporteCargando} loading={exportando} onClick={() => void descargarPdf()} className="ml-auto">
            {exportando ? "Generando PDF..." : "Descargar PDF"}
          </AppButton>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <div>
            <p className="mb-1 text-xs text-muted-foreground">Productos</p>
            <BuscadorMultiple
              opciones={catalogoProductos.map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}` }))}
              valores={reporteProductoIds}
              onChange={setReporteProductoIds}
              placeholder="Filtrar productos"
            />
          </div>
          <div>
            <p className="mb-1 text-xs text-muted-foreground">Bodegas</p>
            <BuscadorMultiple
              opciones={bodegas.map((item) => ({ id: item.id, label: item.nombre }))}
              valores={reporteBodegaIds}
              onChange={setReporteBodegaIds}
              placeholder="Filtrar bodegas"
            />
          </div>
          <div>
            <p className="mb-1 text-xs text-muted-foreground">Desde</p>
            <Input type="date" value={reporteDesde} onChange={(event) => setReporteDesde(event.target.value)} />
          </div>
          <div>
            <p className="mb-1 text-xs text-muted-foreground">Hasta</p>
            <Input type="date" value={reporteHasta} onChange={(event) => setReporteHasta(event.target.value)} />
          </div>
        </div>

        {reporteCargando && <p className="text-sm text-muted-foreground">Cargando reporte...</p>}
        <div ref={reporteRef} className="bg-white text-black">
          <img src={logoEmpresa ?? "/logos/logo_injoe_web.png"} alt="Logo de la empresa" className="mb-4 h-16 max-w-[220px] object-contain object-left" crossOrigin="anonymous" />
          <h1 className="text-xl font-bold">Listado de productos y kardex</h1>
          <p className="mb-4 text-sm">
            {puntoNombre ?? "Punto activo"} · {new Date().toLocaleString("es-EC")}
            {reporteHasta ? ` · Stock al ${reporteHasta}` : " · Stock actual"}
            {reporteBodegaIds.length > 0 ? " · Filtrado por bodega" : ""}
          </p>
          {reporte.map((fila) => (
            <section key={fila.producto.id} className="mb-6 overflow-hidden rounded-lg border border-neutral-200">
              <div className="flex flex-wrap items-start justify-between gap-2 bg-neutral-50 px-4 py-3">
                <div>
                  <h3 className="font-semibold">{fila.producto.codigo} — {fila.producto.nombre}</h3>
                  <p className="text-xs text-neutral-600">
                    Precio {formatoPrecio(fila.producto.precioVenta)} · Impuesto {etiquetaImpuesto(fila.producto.tipoImpuesto)}
                    {fila.producto.categoriaNombre ? ` · ${fila.producto.categoriaNombre}` : ""}
                  </p>
                </div>
                <p className="text-sm font-semibold">Stock al corte: {formatoCantidad(fila.stockCorte)}</p>
              </div>
              <div className="px-4 py-3">
                <table className="mb-3 w-full border-collapse text-xs">
                  <thead>
                    <tr className="border-b text-left">
                      <th className="py-1">Bodega</th>
                      <th className="py-1 text-right">Stock</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fila.existencias.length === 0 && (
                      <tr><td colSpan={2} className="py-1 text-neutral-500">Sin stock en las bodegas filtradas</td></tr>
                    )}
                    {fila.existencias.map((item) => (
                      <tr key={item.bodegaId} className="border-b">
                        <td className="py-1">{item.bodegaNombre}</td>
                        <td className="py-1 text-right">{formatoCantidad(item.cantidad)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <table className="w-full border-collapse text-xs">
                  <thead>
                    <tr className="border-b text-left">
                      <th className="py-1">Fecha</th>
                      <th>Lote</th>
                      <th>Tipo</th>
                      <th>Bodega</th>
                      <th className="text-right">Cant.</th>
                      <th className="text-right">Stock</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fila.kardex.length === 0 && (
                      <tr><td colSpan={6} className="py-2 text-neutral-500">Sin movimientos en el rango seleccionado</td></tr>
                    )}
                    {fila.kardex.map((item) => (
                      <tr key={`${item.movimientoId}-${item.codigo}`} className="border-b">
                        <td className="py-1">{formatoFecha(item.creadoEn)}</td>
                        <td>{item.codigo}</td>
                        <td>{etiquetaMovimiento(item.tipo)}</td>
                        <td>{item.bodegaDestinoNombre ? `${item.bodegaNombre} → ${item.bodegaDestinoNombre}` : item.bodegaNombre}</td>
                        <td className="text-right">{formatoCantidad(item.cantidad)}</td>
                        <td className="text-right">
                          {formatoCantidad(item.stockOrigenDespues)}
                          {item.stockDestinoDespues != null ? ` / ${formatoCantidad(item.stockDestinoDespues)}` : ""}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
          {!reporteCargando && reporte.length === 0 && (
            <p className="text-sm text-neutral-500">No hay productos para los filtros seleccionados.</p>
          )}
        </div>

        <div className="flex items-center justify-between border-t pt-3 text-sm">
          <p>
            {reporteTotal === 0
              ? "0 productos"
              : `${reportePage * reportePageSize + 1}–${Math.min((reportePage + 1) * reportePageSize, reporteTotal)} de ${reporteTotal}`}
          </p>
          <div className="flex items-center gap-2">
            <select
              className="h-9 rounded-md border px-2"
              value={reportePageSize}
              onChange={(event) => setReportePageSize(Number(event.target.value))}
            >
              {[5, 10, 20].map((size) => <option key={size} value={size}>{size} / pág.</option>)}
            </select>
            <AppButton type="button" variant="outline" disabled={reportePage === 0} onClick={() => setReportePage((actual) => actual - 1)}>Anterior</AppButton>
            <AppButton
              type="button"
              variant="outline"
              disabled={(reportePage + 1) * reportePageSize >= reporteTotal}
              onClick={() => setReportePage((actual) => actual + 1)}
            >
              Siguiente
            </AppButton>
          </div>
        </div>
      </div>
    </AppModal>
  );
}
