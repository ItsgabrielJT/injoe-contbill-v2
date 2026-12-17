"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { listarClientes } from "@/modules/clientes/infrastructure/clientes-api";
import { listarBodegas, listarExistencias, listarProductos } from "@/modules/inventario/infrastructure/inventario-api";
import type { Bodega, Existencia } from "@/modules/inventario/domain/entities";
import { listarServicios } from "@/modules/servicios/infrastructure/servicios-api";
import { obtenerEmpresa } from "@/modules/configuracion/infrastructure/configuracion-api";
import {
  etiquetaEstado,
  mensajeErrorSri,
  type EstadoFactura,
  type Factura,
  type FacturaInput,
  type FormaPago,
  type TipoCreditoVenta,
} from "@/modules/facturacion/domain/entities";
import { FACTURACION_KEY } from "@/modules/facturacion/domain/query-keys";
import {
  cancelarFactura,
  cronogramaVistaPrevia,
  eliminarFactura,
  enviarSri,
  guardarFactura,
  listarFacturas,
  listarFacturasReporte,
  listarFormasPago,
  listarTiposCreditoVenta,
  obtenerFactura,
  reintentarAutomaticosFactura,
} from "@/modules/facturacion/infrastructure/facturacion-api";
import { FacturaFormModal } from "@/modules/facturacion/presentation/modals/factura-form-modal";
import { FacturacionEstadisticas } from "@/modules/facturacion/presentation/pages/facturacion-estadisticas";
import { FacturasTableSection } from "@/modules/facturacion/presentation/sections/facturas-table-section";
import { FacturaDetailDrawer } from "@/modules/facturacion/presentation/sections/factura-detail-drawer";
import type { DataTableQueryParams } from "@/shared/components/data-table";
import { ConfirmDialog } from "@/shared/components/ConfirmDialog";
import { PageHeader } from "@/shared/components/page-header";
import { Portal } from "@/shared/components/portal";
import { Button } from "@/shared/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { cargarLogoEmpresa } from "@/shared/lib/logo-empresa";
import { listarTodasLasPaginas } from "@/shared/lib/listar-todas-las-paginas";

/** Convierte los parámetros de la tabla en filtros del reporte PDF (mismos filtros que el listado). */
function filtrosDesdeTabla(params: DataTableQueryParams) {
  const clienteId = typeof params.cliente_id === "string" ? Number(params.cliente_id) : undefined;
  return {
    search: params.search,
    estado: (params.estado as EstadoFactura | undefined) || undefined,
    cliente_id: clienteId && Number.isInteger(clienteId) && clienteId > 0 ? clienteId : undefined,
    fecha_desde: typeof params.fecha_desde === "string" && params.fecha_desde ? params.fecha_desde : undefined,
    fecha_hasta: typeof params.fecha_hasta === "string" && params.fecha_hasta ? params.fecha_hasta : undefined,
    filters: typeof params.filters === "string" && params.filters ? params.filters : undefined,
    sort: params.sort,
  };
}

/** Página de FACTURACIÓN: listado con filtros y export, drawer de detalle (acciones dentro), modal de factura y reporte PDF. */
export function FacturacionPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const [vista, setVista] = useState<"facturas" | "estadisticas">("facturas");
  const [error, setError] = useState<string | null>(null);
  const [exito, setExito] = useState<string | null>(null);
  const [enviandoId, setEnviandoId] = useState<number | null>(null);
  const [modalAbierto, setModalAbierto] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [edicion, setEdicion] = useState<Factura | null>(null);
  const [eliminar, setEliminar] = useState<Factura | null>(null);
  const [cancelar, setCancelar] = useState<Factura | null>(null);
  const [cancelando, setCancelando] = useState(false);
  const [errorCancelar, setErrorCancelar] = useState<string | null>(null);
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const facturaParam = searchParams.get("factura");
  const [tiposCredito, setTiposCredito] = useState<TipoCreditoVenta[]>([]);
  const [detalle, setDetalle] = useState<Factura | null>(null);
  const [reporteUrl, setReporteUrl] = useState<string | null>(null);
  const [generandoReporte, setGenerandoReporte] = useState(false);
  const [formas, setFormas] = useState<FormaPago[]>([]);
  const [bodegas, setBodegas] = useState<Bodega[]>([]);
  const [existencias, setExistencias] = useState<Record<number, Existencia[]>>({});
  const existenciasRef = useRef<Record<number, Existencia[]>>({});
  existenciasRef.current = existencias;
  const [empresa, setEmpresa] = useState({
    nombre: "INJOE",
    ruc: "",
    direccion: "",
    direccionSucursal: "",
    telefono: "",
    correo: "",
    entornoSri: "1",
    logoUrl: null as string | null,
  });

  /** Invalida el listado (y sus totales) para que la tabla vuelva a consultar. */
  const refrescarListado = useCallback(
    () => queryClient.invalidateQueries({ queryKey: [FACTURACION_KEY, "listado"] }),
    [queryClient],
  );

  const cargarCatalogos = useCallback(async () => {
    if (!token) return;
    const [fps, emp, bds] = await Promise.all([
      listarFormasPago(token),
      obtenerEmpresa(token),
      listarTodasLasPaginas((page, size) => listarBodegas(token, { page, size, activo: true })),
    ]);
    setFormas(fps);
    setBodegas(bds);
    listarTiposCreditoVenta(token).then(setTiposCredito).catch(() => setTiposCredito([]));
    setEmpresa({
      nombre: emp.nombre,
      ruc: emp.ruc,
      direccion: emp.direccion,
      direccionSucursal: puntoActivo?.direccion || emp.direccion,
      telefono: emp.telefono ?? "",
      correo: emp.correo ?? "",
      entornoSri: emp.entornoSri,
      logoUrl: await cargarLogoEmpresa(token),
    });
  }, [token, puntoActivo?.direccion]);

  const cargarExistencias = useCallback(async (productoId: number) => {
    if (!token) return [];
    if (existenciasRef.current[productoId]) return existenciasRef.current[productoId];
    const filas = await listarExistencias(token, productoId);
    setExistencias((prev) => {
      const next = { ...prev, [productoId]: filas };
      existenciasRef.current = next;
      return next;
    });
    return filas;
  }, [token]);

  const buscarClientesFactura = useCallback(async (texto: string) => {
    return listarTodasLasPaginas((page, size) =>
      listarClientes(token, { page, size, search: texto || undefined, activo: true }),
    );
  }, [token]);

  const buscarProductosFactura = useCallback(async (texto: string) => {
    return listarTodasLasPaginas((page, size) =>
      listarProductos(token, { page, size, search: texto || undefined, activo: true }),
    );
  }, [token]);

  const buscarServiciosFactura = useCallback(async (texto: string) => {
    return listarTodasLasPaginas((page, size) =>
      listarServicios(token, { page, size, search: texto || undefined, activo: true }),
    );
  }, [token]);

  const descargarPdf = useCallback(async (row: Factura) => {
    try {
      const { descargarPdfFactura } = await import("@/modules/facturacion/presentation/pdf/invoice-pdf");
      await descargarPdfFactura(row, empresa);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo generar el PDF");
    }
  }, [empresa]);

  useEffect(() => { void cargarCatalogos(); }, [cargarCatalogos, puntoActivo?.id]);
  useEffect(() => () => { if (reporteUrl) URL.revokeObjectURL(reporteUrl); }, [reporteUrl]);

  async function abrirDetalle(row: Factura) {
    try {
      setDetalle(await obtenerFactura(token, row.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo abrir el detalle");
    }
  }

  /** Cierra el detalle y quita ?factura=ID de la URL (sin tocar otros parámetros). */
  function cerrarDetalle() {
    setDetalle(null);
    const params = new URLSearchParams(window.location.search);
    if (!params.has("factura")) return;
    params.delete("factura");
    const query = params.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }

  /** Deep link ?factura=ID: abre el detalle existente al cargar. */
  useEffect(() => {
    if (!token || !facturaParam) return;
    const id = Number(facturaParam);
    if (!Number.isInteger(id) || id <= 0) return;
    let vigente = true;
    obtenerFactura(token, id)
      .then((factura) => {
        if (vigente) setDetalle(factura);
      })
      .catch((err) => {
        if (vigente) setError(err instanceof ApiError ? err.message : "No se pudo abrir la factura");
      });
    return () => {
      vigente = false;
    };
  }, [token, facturaParam]);

  /** Recarga la factura abierta en el drawer (si es la misma) tras una acción sobre ella. */
  async function recargarDetalleSi(id: number) {
    if (detalle?.id !== id) return;
    try {
      setDetalle(await obtenerFactura(token, id));
    } catch {
      // Si falla la recarga, el drawer conserva los datos previos.
    }
  }

  /** Tras cobrar desde el detalle: recarga la factura abierta (saldo y cobros) y la lista. */
  async function alCobrarDetalle(factura: Factura) {
    setDetalle(await obtenerFactura(token, factura.id));
    await refrescarListado();
  }

  /** Reintenta inventario y CxC de la factura abierta y recarga su detalle. Los errores los muestra el drawer. */
  async function reintentarDetalle(factura: Factura) {
    await reintentarAutomaticosFactura(token, factura.id);
    setDetalle(await obtenerFactura(token, factura.id));
    setExito(`Operaciones automáticas de ${factura.numero} reintentadas.`);
    await refrescarListado();
  }

  function abrirNueva() {
    setEdicion(null);
    setModalAbierto(true);
  }

  /** Editar desde la tabla o el drawer: el drawer se cierra y el modal carga la factura. */
  function abrirEdicion(factura: Factura) {
    if (detalle) cerrarDetalle();
    setEdicion(factura);
    setModalAbierto(true);
  }

  const vistaPreviaCronograma = useCallback((body: FacturaInput) => cronogramaVistaPrevia(token, body), [token]);

  async function guardar(body: FacturaInput) {
    setGuardando(true);
    try {
      await guardarFactura(token, body, edicion?.id);
      setModalAbierto(false);
      setEdicion(null);
      setExito("Factura guardada");
      await refrescarListado();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar");
    } finally {
      setGuardando(false);
    }
  }

  async function enviar(row: Factura) {
    setError(null);
    setEnviandoId(row.id);
    setExito(`Enviando ${row.numero} al SRI. El sistema actualizará el estado enseguida.`);
    try {
      const actualizada = await enviarSri(token, row.id);
      if (actualizada.estado === "AUTORIZADA") {
        setExito(`Factura ${row.numero} enviada. El SRI ya la autorizó.`);
      } else if (actualizada.estado === "PENDIENTE_AUTORIZACION" || actualizada.estado === "ENVIADA") {
        setExito(`Factura ${row.numero} enviada. El SRI la recibió y el sistema actualizará el estado al autorizarla.`);
      } else if (actualizada.estado === "RECHAZADA") {
        setError(mensajeErrorSri(actualizada.reasonError) || "El SRI rechazó la factura.");
        setExito(null);
      } else {
        setExito(`Factura ${row.numero} enviada. Estado: ${etiquetaEstado(actualizada.estado)}.`);
      }
      await refrescarListado();
      await recargarDetalleSi(row.id);
    } catch (err) {
      setExito(null);
      setError(err instanceof ApiError ? err.message : "No se pudo enviar al SRI");
      await refrescarListado();
    } finally {
      setEnviandoId(null);
    }
  }

  async function abrirReporte(params: DataTableQueryParams) {
    setGenerandoReporte(true);
    try {
      const filtros = filtrosDesdeTabla(params);
      const [facturas, primera] = await Promise.all([
        listarFacturasReporte(token, filtros),
        listarFacturas(token, { ...filtros, page: 1, size: 1 }),
      ]);
      const { blobReporteFacturas } = await import("@/modules/facturacion/presentation/pdf/factura-reporte-pdf");
      const blob = await blobReporteFacturas({
        facturas,
        totales: primera.totales,
        empresa: empresa.nombre,
        filtros: [params.search && `Búsqueda: ${params.search}`, filtros.estado && `Estado: ${etiquetaEstado(filtros.estado)}`].filter(Boolean).join(" · ") || "Todas las facturas",
        logo: empresa.logoUrl ?? undefined,
      });
      if (reporteUrl) URL.revokeObjectURL(reporteUrl);
      setReporteUrl(URL.createObjectURL(blob));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo generar el reporte");
    } finally {
      setGenerandoReporte(false);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Facturación" description="Borradores, envío al SRI, PDF RIDE y estadísticas." />

      {error && <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</div>}
      {exito && <div className="whitespace-pre-wrap rounded-lg border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-primary">{exito}</div>}

      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "estadisticas" ? "estadisticas" : "facturas")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="facturas">Facturas</TabsTrigger>
          <TabsTrigger value="estadisticas">Estadísticas</TabsTrigger>
        </TabsList>
        <TabsContent value="facturas" className="flex min-h-0 flex-1 flex-col pt-4">
          <FacturasTableSection
            enviandoId={enviandoId}
            generandoReporte={generandoReporte}
            onNueva={abrirNueva}
            onReporte={(params) => void abrirReporte(params)}
            onAbrir={(fila) => void abrirDetalle(fila)}
            onEditar={abrirEdicion}
            onEnviar={(fila) => void enviar(fila)}
            onEliminar={setEliminar}
            onCancelar={setCancelar}
            onDescargarPdf={(fila) => void descargarPdf(fila)}
          />
        </TabsContent>
        <TabsContent value="estadisticas" className="flex min-h-0 flex-1 flex-col pt-4">
          <FacturacionEstadisticas token={token} />
        </TabsContent>
      </Tabs>

      <FacturaDetailDrawer
        factura={detalle}
        enviandoId={enviandoId}
        onClose={cerrarDetalle}
        onDescargarPdf={(fila) => void descargarPdf(fila)}
        onEditar={abrirEdicion}
        onEnviar={(fila) => void enviar(fila)}
        onEliminar={setEliminar}
        onCancelar={setCancelar}
        onReintentar={reintentarDetalle}
        onCobrado={alCobrarDetalle}
      />

      <FacturaFormModal
        abierto={modalAbierto}
        cargando={guardando}
        factura={edicion}
        formasPago={formas}
        bodegas={bodegas}
        existencias={existencias}
        onCargarExistencias={cargarExistencias}
        onBuscarClientes={buscarClientesFactura}
        onBuscarProductos={buscarProductosFactura}
        onBuscarServicios={buscarServiciosFactura}
        tiposCredito={tiposCredito}
        onVistaPrevia={vistaPreviaCronograma}
        onClose={() => { setModalAbierto(false); setEdicion(null); }}
        onSubmit={guardar}
      />

      {reporteUrl && (
        <Portal>
          <div className="fixed inset-0 z-[80] flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-black/50" onClick={() => setReporteUrl(null)} />
            <div className="relative flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-card shadow-elegant">
              <div className="flex items-center justify-between border-b px-5 py-3">
                <h2 className="text-lg font-semibold">Reporte de facturas</h2>
                <div className="flex gap-2">
                  <Button onClick={() => {
                    const a = document.createElement("a");
                    a.href = reporteUrl;
                    a.download = "reporte-facturas.pdf";
                    a.click();
                  }}>Descargar PDF</Button>
                  <Button variant="outline" onClick={() => setReporteUrl(null)}>Cerrar</Button>
                </div>
              </div>
              <iframe title="Reporte de facturas" src={reporteUrl} className="h-full w-full bg-white" />
            </div>
          </div>
        </Portal>
      )}

      <ConfirmDialog
        open={Boolean(eliminar)}
        title="Eliminar factura"
        description={eliminar ? `¿Eliminar ${eliminar.numero}? Se restará el secuencial si es la última.` : ""}
        confirmText="Eliminar"
        onClose={() => setEliminar(null)}
        onConfirm={async () => {
          if (!eliminar) return;
          const id = eliminar.id;
          try {
            await eliminarFactura(token, id);
            setEliminar(null);
            if (detalle?.id === id) cerrarDetalle();
            await refrescarListado();
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "No se pudo eliminar");
            setEliminar(null);
          }
        }}
      />

      <VoidReasonDialog
        open={Boolean(cancelar)}
        onOpenChange={(siguiente) => {
          if (cancelando) return;
          if (!siguiente) {
            setCancelar(null);
            setErrorCancelar(null);
          }
        }}
        title="Cancelar factura"
        description={cancelar ? `Se cancelará la factura ${cancelar.numero}. No se puede cancelar si tiene cobros vigentes.` : ""}
        confirmLabel="Cancelar factura"
        reasonLabel="Motivo de cancelación"
        idPrefix="cancelar-factura"
        loading={cancelando}
        error={errorCancelar}
        onConfirm={async (motivo) => {
          if (!cancelar) return;
          const id = cancelar.id;
          setCancelando(true);
          setErrorCancelar(null);
          try {
            await cancelarFactura(token, id, motivo);
            setCancelar(null);
            setExito("Factura cancelada");
            await refrescarListado();
            await recargarDetalleSi(id);
          } catch (err) {
            // El diálogo se queda abierto y muestra el error (p. ej. 409 por cobros vigentes).
            setErrorCancelar(err instanceof ApiError ? err.message : "No se pudo cancelar la factura");
          } finally {
            setCancelando(false);
          }
        }}
      />
    </div>
  );
}
