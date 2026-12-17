"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { GridColDef, GridSortModel } from "@mui/x-data-grid";
import { Ban, BarChart3, FileText, Loader2, Plus, Search, Send, Trash2 } from "lucide-react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { listarClientes } from "@/modules/clientes/infrastructure/clientes-api";
import { listarBodegas, listarExistencias, listarProductos } from "@/modules/inventario/infrastructure/inventario-api";
import type { Bodega, Existencia } from "@/modules/inventario/domain/entities";
import { listarServicios } from "@/modules/servicios/infrastructure/servicios-api";
import { obtenerEmpresa } from "@/modules/configuracion/infrastructure/configuracion-api";
import {
  etiquetaEstado,
  mensajeErrorSri,
  nombreCliente,
  type EstadoFactura,
  type Factura,
  type FacturaInput,
  type FormaPago,
  type TipoCreditoVenta,
  type TotalesFactura,
} from "@/modules/facturacion/domain/entities";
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
import { ChipEstado } from "@/modules/facturacion/presentation/components/chip-estado";
import { FacturaFormDrawer } from "@/modules/facturacion/presentation/forms/factura-form-drawer";
import { FacturaDetalleDialog } from "@/modules/facturacion/presentation/modals/factura-detalle-dialog";
import { FacturacionEstadisticas } from "@/modules/facturacion/presentation/pages/facturacion-estadisticas";
import { ConfirmDialog } from "@/shared/components/ConfirmDialog";
import { MuiDataTable } from "@/shared/components/MuiDataTable";
import { ordenServidor } from "@/shared/lib/orden-servidor";
import {
  AdvancedFilterChips,
  AdvancedFilterPopover,
  serializeConditions,
  type AdvancedFilterCondition,
  type AdvancedFilterField,
} from "@/shared/components/data-table/advanced-filter";
import { Portal } from "@/shared/components/portal";
import { Button } from "@/shared/components/ui/button";
import { Input } from "@/shared/components/ui/input";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { cargarLogoEmpresa } from "@/shared/lib/logo-empresa";
import { listarTodasLasPaginas } from "@/shared/lib/listar-todas-las-paginas";

const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "numero", label: "NÚMERO", type: "text" },
  { key: "clave_acceso", label: "CLAVE DE ACCESO", type: "text" },
  {
    key: "estado",
    label: "ESTADO",
    type: "enum",
    options: [
      { value: "BORRADOR", label: "BORRADOR" },
      { value: "ENVIADA", label: "ENVIADA" },
      { value: "PENDIENTE_AUTORIZACION", label: "PENDIENTE" },
      { value: "AUTORIZADA", label: "AUTORIZADA" },
      { value: "RECHAZADA", label: "RECHAZADA" },
      { value: "CANCELADA", label: "CANCELADA" },
    ],
  },
  {
    key: "tipo_receptor",
    label: "TIPO DE RECEPTOR",
    type: "enum",
    options: [
      { value: "cliente", label: "CLIENTE" },
      { value: "consumidor_final", label: "CONSUMIDOR FINAL" },
    ],
  },
  { key: "cliente", label: "CLIENTE", type: "text" },
  { key: "identificacion", label: "IDENTIFICACIÓN", type: "text" },
  { key: "fecha_emision", label: "FECHA DE EMISIÓN", type: "date" },
  { key: "fecha_vencimiento", label: "FECHA DE VENCIMIENTO", type: "date" },
  { key: "subtotal", label: "SUBTOTAL", type: "number" },
  { key: "iva", label: "IVA", type: "number" },
  { key: "total", label: "TOTAL", type: "number" },
  { key: "creado_en", label: "CREADO EN", type: "date" },
];

/** Campo de la columna MUI -> campo de la lista blanca del backend (orden del servidor). */
const MAPA_ORDEN: Record<string, string> = {
  numero: "numero",
  clienteNombres: "cliente",
  clienteIdentificacion: "identificacion",
  estado: "estado",
  fechaEmision: "fecha_emision",
  subtotal: "subtotal",
  total: "total",
};

const VACIO_TOTALES: TotalesFactura = { cantidad: 0, subtotal: 0, iva15: 0, iva5: 0, iva0: 0, total: 0 };

function dinero(valor: number): string {
  return Number(valor ?? 0).toFixed(2);
}

export function FacturacionPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const [pestana, setPestana] = useState<"facturas" | "estadisticas">("facturas");
  const [rows, setRows] = useState<Factura[]>([]);
  const [total, setTotal] = useState(0);
  const [totales, setTotales] = useState<TotalesFactura>(VACIO_TOTALES);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [estado, setEstado] = useState<"" | EstadoFactura>("");
  const [condiciones, setCondiciones] = useState<AdvancedFilterCondition[]>([]);
  const [modeloOrden, setModeloOrden] = useState<GridSortModel>([]);
  const ordenParam = useMemo(() => ordenServidor(modeloOrden, MAPA_ORDEN), [modeloOrden]);
  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exito, setExito] = useState<string | null>(null);
  const [enviandoId, setEnviandoId] = useState<number | null>(null);
  const [drawer, setDrawer] = useState(false);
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

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search), 400);
    return () => clearTimeout(timer);
  }, [search]);

  const filtros = useMemo(() => ({
    search: debounced || undefined,
    estado: estado || undefined,
    filters: serializeConditions(condiciones),
    sort: ordenParam,
  }), [debounced, estado, condiciones, ordenParam]);

  const cargar = useCallback(async (opciones?: { silencioso?: boolean }) => {
    if (!token) return;
    if (!opciones?.silencioso) setCargando(true);
    try {
      const lista = await listarFacturas(token, { page: page + 1, size: pageSize, ...filtros });
      setRows(lista.data);
      setTotal(lista.total);
      setTotales(lista.totales);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudieron cargar las facturas");
    } finally {
      setCargando(false);
    }
  }, [token, page, pageSize, filtros]);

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

  useEffect(() => { void cargar(); }, [cargar, puntoActivo?.id]);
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

  /** Tras cobrar desde el detalle: recarga la factura abierta (saldo y cobros) y la lista. */
  async function alCobrarDetalle(factura: Factura) {
    setDetalle(await obtenerFactura(token, factura.id));
    await cargar({ silencioso: true });
  }

  /** Reintenta inventario y CxC de la factura abierta y recarga su detalle. Los errores los muestra el diálogo. */
  async function reintentarDetalle(factura: Factura) {
    await reintentarAutomaticosFactura(token, factura.id);
    setDetalle(await obtenerFactura(token, factura.id));
    setExito(`Operaciones automáticas de ${factura.numero} reintentadas.`);
    await cargar({ silencioso: true });
  }

  const vistaPreviaCronograma = useCallback((body: FacturaInput) => cronogramaVistaPrevia(token, body), [token]);

  const columns = useMemo<GridColDef[]>(() => [
    {
      field: "numero",
      headerName: "Número",
      minWidth: 170,
      flex: 0.8,
      renderCell: ({ row }) => (
        <button
          type="button"
          className="text-left font-medium text-primary hover:underline"
          onClick={(event) => {
            event.stopPropagation();
            void abrirDetalle(row);
          }}
        >
          {row.numero}
        </button>
      ),
    },
    { field: "clienteNombres", headerName: "Cliente", minWidth: 170, flex: 1, valueGetter: (_v, row) => nombreCliente(row) },
    { field: "clienteIdentificacion", headerName: "Identificación", minWidth: 130, valueGetter: (_v, row) => row.tipoReceptor === "consumidor_final" ? "9999999999999" : row.clienteIdentificacion || "—" },
    {
      field: "estado",
      headerName: "Estado",
      minWidth: 160,
      valueGetter: (_v, row) => etiquetaEstado(row.estado),
      renderCell: ({ row }) => <ChipEstado estado={row.estado} enviando={enviandoId === row.id} />,
    },
    { field: "fechaEmision", headerName: "Emisión", minWidth: 110 },
    { field: "formaPagoNombre", headerName: "Forma de pago", minWidth: 140, sortable: false, valueGetter: (_v, row) => row.formaPagoNombre || "—" },
    { field: "subtotal", headerName: "Subtotal", minWidth: 110, type: "number", valueFormatter: (value) => dinero(Number(value)) },
    { field: "iva15", headerName: "IVA 15%", sortable: false, minWidth: 100, type: "number", valueFormatter: (value) => dinero(Number(value)) },
    { field: "iva5", headerName: "IVA 5%", sortable: false, minWidth: 90, type: "number", valueFormatter: (value) => dinero(Number(value)) },
    { field: "iva0", headerName: "IVA 0%", sortable: false, minWidth: 90, type: "number", valueFormatter: (value) => dinero(Number(value)) },
    { field: "total", headerName: "Total", minWidth: 110, type: "number", valueFormatter: (value) => dinero(Number(value)) },
    {
      field: "acciones",
      headerName: "",
      width: 230,
      sortable: false,
      renderCell: ({ row }) => (
        <div className="flex gap-1">
          <Button size="icon" variant="ghost" title="Detalle" onClick={() => void abrirDetalle(row)}><Search className="h-4 w-4" /></Button>
          <Button size="icon" variant="ghost" title="PDF" onClick={() => void descargarPdf(row)}><FileText className="h-4 w-4" /></Button>
          {(row.estado === "BORRADOR" || row.estado === "RECHAZADA") && (
            <Button size="sm" variant="outline" onClick={() => { setEdicion(row); setDrawer(true); }}>Editar</Button>
          )}
          {row.estado === "BORRADOR" && (
            <>
              <Button size="icon" variant="ghost" title="Enviar SRI" disabled={enviandoId === row.id} onClick={() => void enviar(row)}>
                {enviandoId === row.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              </Button>
              <Button size="icon" variant="ghost" title="Eliminar" disabled={enviandoId === row.id} onClick={() => setEliminar(row)}><Trash2 className="h-4 w-4" /></Button>
            </>
          )}
          {["RECHAZADA", "PENDIENTE_AUTORIZACION"].includes(row.estado) && (
            <Button size="sm" variant="outline" disabled={enviandoId === row.id} onClick={() => void enviar(row)}>
              {enviandoId === row.id ? <><Loader2 className="mr-1 h-4 w-4 animate-spin" /> Enviando</> : "Reenviar"}
            </Button>
          )}
          {row.estado !== "CANCELADA" && row.estado !== "ENVIADA" && (
            <Button size="icon" variant="ghost" title="Cancelar factura" onClick={() => setCancelar(row)}><Ban className="h-4 w-4 text-destructive" /></Button>
          )}
        </div>
      ),
    },
  ], [descargarPdf, enviandoId, token]);

  async function guardar(body: FacturaInput) {
    setGuardando(true);
    try {
      await guardarFactura(token, body, edicion?.id);
      setDrawer(false);
      setEdicion(null);
      setExito("Factura guardada");
      await cargar();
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
    setRows((prev) => prev.map((factura) => (factura.id === row.id ? { ...factura, estado: "ENVIADA" } : factura)));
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
      await cargar({ silencioso: true });
    } catch (err) {
      setExito(null);
      setError(err instanceof ApiError ? err.message : "No se pudo enviar al SRI");
      await cargar({ silencioso: true });
    } finally {
      setEnviandoId(null);
    }
  }

  async function abrirReporte() {
    setGenerandoReporte(true);
    try {
      const facturas = await listarFacturasReporte(token, filtros);
      const { blobReporteFacturas } = await import("@/modules/facturacion/presentation/pdf/factura-reporte-pdf");
      const blob = await blobReporteFacturas({
        facturas,
        totales,
        empresa: empresa.nombre,
        filtros: [debounced && `Búsqueda: ${debounced}`, estado && `Estado: ${etiquetaEstado(estado)}`].filter(Boolean).join(" · ") || "Todas las facturas",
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
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Facturación</h1>
          <p className="text-sm text-muted-foreground">Borradores, envío al SRI, PDF RIDE y estadísticas.</p>
        </div>
        {pestana === "facturas" && (
          <div className="flex gap-2">
            <Button variant="outline" disabled={generandoReporte} onClick={() => void abrirReporte()}>
              <FileText className="mr-2 h-4 w-4" /> {generandoReporte ? "Generando..." : "Reporte PDF"}
            </Button>
            <Button onClick={() => { setEdicion(null); setDrawer(true); }}><Plus className="h-4 w-4 mr-2" /> Nueva factura</Button>
          </div>
        )}
      </div>

      <div className="flex gap-1 rounded-lg border p-1 w-fit">
        <button type="button" className={`rounded-md px-3 py-1.5 text-sm ${pestana === "facturas" ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`} onClick={() => setPestana("facturas")}>
          <span className="inline-flex items-center gap-2"><FileText className="h-4 w-4" /> Facturas</span>
        </button>
        <button type="button" className={`rounded-md px-3 py-1.5 text-sm ${pestana === "estadisticas" ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`} onClick={() => setPestana("estadisticas")}>
          <span className="inline-flex items-center gap-2"><BarChart3 className="h-4 w-4" /> Estadísticas</span>
        </button>
      </div>

      {error && <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</div>}
      {exito && <div className="rounded-lg border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-primary whitespace-pre-wrap">{exito}</div>}

      {pestana === "estadisticas" ? (
        <FacturacionEstadisticas token={token} />
      ) : (
        <>
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative w-full sm:max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input value={search} onChange={(e) => { setSearch(e.target.value); setPage(0); }} placeholder="Buscar número, cliente o cédula/RUC" className="pl-10" />
            </div>
            <select className="flex h-10 rounded-md border px-3 text-sm bg-background sm:w-52" value={estado} onChange={(e) => { setEstado(e.target.value as "" | EstadoFactura); setPage(0); }}>
              <option value="">Todos</option>
              <option value="BORRADOR">Borrador</option>
              <option value="PENDIENTE_AUTORIZACION">Pendiente</option>
              <option value="AUTORIZADA">Autorizada</option>
              <option value="RECHAZADA">Rechazada</option>
              <option value="CANCELADA">Cancelada</option>
            </select>
            <AdvancedFilterPopover
              fields={CAMPOS_AVANZADOS}
              conditions={condiciones}
              onChange={(next) => { setCondiciones(next); setPage(0); }}
            />
          </div>
          <AdvancedFilterChips
            fields={CAMPOS_AVANZADOS}
            conditions={condiciones}
            onRemove={(index) => { setCondiciones((actual) => actual.filter((_, i) => i !== index)); setPage(0); }}
          />
          <MuiDataTable
            rows={rows}
            columns={columns}
            loading={cargando}
            page={page}
            pageSize={pageSize}
            rowCount={total}
            paginationMode="server"
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
            storageKey="contbill.facturas.columnas"
            showToolbar
            className="tabla-columnas-fijas"
            sortModel={modeloOrden}
            onSortModelChange={(model) => {
              setModeloOrden(model);
              setPage(0);
            }}
            footerTotalFields={["subtotal", "iva15", "iva5", "iva0", "total"]}
            footerTotalLabel="Total general"
            footerTotalValues={{
              subtotal: totales.subtotal,
              iva15: totales.iva15,
              iva5: totales.iva5,
              iva0: totales.iva0,
              total: totales.total,
            }}
          />
        </>
      )}

      <FacturaFormDrawer
        abierto={drawer}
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
        onClose={() => { setDrawer(false); setEdicion(null); }}
        onSubmit={guardar}
      />
      <FacturaDetalleDialog factura={detalle} onClose={cerrarDetalle} onReintentar={reintentarDetalle} onCobrado={alCobrarDetalle} />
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
        onClose={() => setEliminar(null)}
        onConfirm={async () => {
          if (!eliminar) return;
          try {
            await eliminarFactura(token, eliminar.id);
            setEliminar(null);
            await cargar();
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
        title="CANCELAR FACTURA"
        description={cancelar ? `SE CANCELARÁ LA FACTURA ${cancelar.numero}. NO SE PUEDE CANCELAR SI TIENE COBROS VIGENTES.` : ""}
        confirmLabel="CANCELAR FACTURA"
        reasonLabel="MOTIVO DE CANCELACIÓN"
        idPrefix="cancelar-factura"
        loading={cancelando}
        error={errorCancelar}
        onConfirm={async (motivo) => {
          if (!cancelar) return;
          setCancelando(true);
          setErrorCancelar(null);
          try {
            await cancelarFactura(token, cancelar.id, motivo);
            setCancelar(null);
            setExito("Factura cancelada");
            await cargar();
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
