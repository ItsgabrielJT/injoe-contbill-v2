"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { GridColDef } from "@mui/x-data-grid";
import Link from "next/link";
import { ArrowLeftRight, Eye, FileText, Plus } from "lucide-react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import {
  TIPOS_MOVIMIENTO,
  etiquetaMovimiento,
  formatoCantidad,
  formatoFecha,
  resumenProductosMovimiento,
  type Bodega,
  type MovimientoInventario,
  type Producto,
  type TipoMovimiento,
} from "@/modules/inventario/domain/entities";
import { descargarElementoComoPdf } from "@/modules/inventario/infrastructure/descargar-pdf";
import {
  listarBodegas,
  listarMovimientos,
  listarProductos,
  registrarMovimiento,
  reporteMovimientos,
} from "@/modules/inventario/infrastructure/inventario-api";
import { BuscadorMultiple } from "@/modules/inventario/presentation/components/buscador-select";
import { AjusteFormDrawer, type AjusteFormValues } from "@/modules/inventario/presentation/forms/ajuste-form-drawer";
import { MovimientoFormDrawer, type MovimientoFormValues } from "@/modules/inventario/presentation/forms/movimiento-form-drawer";
import type { GridSortModel } from "@mui/x-data-grid";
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
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { cargarLogoEmpresa } from "@/shared/lib/logo-empresa";
import { formatearNumero } from "@/shared/lib/formato";
import { aFormatoOracion } from "@/shared/lib/formato";

type Periodo = "mes" | "trimestre" | "semestre" | "anio" | "rango";

const CAMPOS_AVANZADOS: AdvancedFilterField[] = [
  { key: "codigo", label: "Lote", type: "text" },
  {
    key: "tipo",
    label: "Tipo",
    type: "enum",
    options: TIPOS_MOVIMIENTO.map((item) => ({ value: item.value, label: aFormatoOracion(item.label) })),
  },
  { key: "bodega", label: "Bodega", type: "text" },
  { key: "origen_tipo", label: "Origen", type: "text" },
  { key: "origen_numero", label: "Número de origen", type: "text" },
  { key: "origen_fecha", label: "Fecha de origen", type: "date" },
  { key: "tercero_nombre", label: "Cliente / proveedor", type: "text" },
  { key: "tercero_identificacion", label: "Identificación del tercero", type: "text" },
  { key: "usuario_nombre", label: "Usuario", type: "text" },
  { key: "motivo", label: "Motivo", type: "text" },
  { key: "creado_en", label: "Creado en", type: "date" },
];

/** Campo de la columna MUI -> campo de la lista blanca del backend (orden del servidor). */
const MAPA_ORDEN: Record<string, string> = {
  codigo: "codigo",
  tipo: "tipo",
  bodegaNombre: "bodega",
  creadoEn: "creado_en",
  terceroNombre: "tercero_nombre",
  usuarioNombre: "usuario_nombre",
};

/** Ruta del comprobante de origen según su tipo; el id del origen se agrega al final. */
const RUTA_ORIGEN: Record<string, string> = {
  COMPRA: "/compras?compra=",
  FACTURA: "/facturacion?factura=",
  NOTA_VENTA_COMPRA: "/notas-venta-compra?nota=",
  NOTA_CREDITO_PROVEEDOR: "/notas-credito-proveedor?nc=",
};

function enlaceComprobante(mov: MovimientoInventario): string | null {
  if (!mov.comprobante || !mov.origenTipo || mov.origenId == null) return null;
  const ruta = RUTA_ORIGEN[mov.origenTipo];
  return ruta ? `${ruta}${mov.origenId}` : null;
}

function rangoPeriodo(periodo: Periodo, desde?: string, hasta?: string): { fecha_desde?: string; fecha_hasta?: string } {
  const ahora = new Date();
  const fin = new Date(ahora);
  fin.setHours(23, 59, 59, 999);
  const inicio = new Date(ahora);
  inicio.setHours(0, 0, 0, 0);
  if (periodo === "mes") inicio.setDate(1);
  if (periodo === "trimestre") inicio.setMonth(Math.floor(inicio.getMonth() / 3) * 3, 1);
  if (periodo === "semestre") inicio.setMonth(inicio.getMonth() < 6 ? 0 : 6, 1);
  if (periodo === "anio") inicio.setMonth(0, 1);
  if (periodo === "rango") {
    return {
      fecha_desde: desde ? new Date(`${desde}T00:00:00`).toISOString() : undefined,
      fecha_hasta: hasta ? new Date(`${hasta}T23:59:59`).toISOString() : undefined,
    };
  }
  return { fecha_desde: inicio.toISOString(), fecha_hasta: fin.toISOString() };
}

export function MovimientosPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const [movimientos, setMovimientos] = useState<MovimientoInventario[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exito, setExito] = useState<string | null>(null);
  const [bodegas, setBodegas] = useState<Bodega[]>([]);
  const [productos, setProductos] = useState<Producto[]>([]);
  const [productoIds, setProductoIds] = useState<number[]>([]);
  const [bodegaIds, setBodegaIds] = useState<number[]>([]);
  const [tipo, setTipo] = useState<string>("all");
  const [periodo, setPeriodo] = useState<Periodo>("mes");
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [condiciones, setCondiciones] = useState<AdvancedFilterCondition[]>([]);
  const filtrosParam = useMemo(() => serializeConditions(condiciones), [condiciones]);
  const [modeloOrden, setModeloOrden] = useState<GridSortModel>([]);
  const ordenParam = useMemo(() => ordenServidor(modeloOrden, MAPA_ORDEN), [modeloOrden]);
  const [totalesMov, setTotalesMov] = useState<{ ingresos: number; salidas: number } | null>(null);
  const [drawerMov, setDrawerMov] = useState(false);
  const [drawerAjuste, setDrawerAjuste] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [detalle, setDetalle] = useState<MovimientoInventario | null>(null);
  const [reporte, setReporte] = useState<MovimientoInventario[] | null>(null);
  const [exportando, setExportando] = useState(false);
  const [logoEmpresa, setLogoEmpresa] = useState<string | null>(null);
  const reporteRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!token) return;
    void cargarLogoEmpresa(token).then(setLogoEmpresa);
  }, [token, puntoActivo?.id]);

  const filtros = useCallback(() => {
    const fechas = rangoPeriodo(periodo, desde, hasta);
    return {
      page: page + 1,
      size: pageSize,
      producto_ids: productoIds.length ? productoIds : undefined,
      bodega_ids: bodegaIds.length ? bodegaIds : undefined,
      tipo: tipo === "all" ? undefined : (tipo as TipoMovimiento),
      filters: filtrosParam,
      sort: ordenParam,
      ...fechas,
    };
  }, [bodegaIds, desde, filtrosParam, hasta, ordenParam, page, pageSize, periodo, productoIds, tipo]);

  const cargar = useCallback(async () => {
    if (!token) return;
    setCargando(true);
    setError(null);
    try {
      const respuesta = await listarMovimientos(token, filtros());
      setMovimientos(respuesta.data);
      setTotal(respuesta.total);
      setTotalesMov(
        respuesta.totales
          ? { ingresos: Number(respuesta.totales.ingresos), salidas: Number(respuesta.totales.salidas) }
          : null,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudieron cargar los movimientos");
    } finally {
      setCargando(false);
    }
  }, [filtros, token]);

  useEffect(() => {
    if (!token) return;
    void Promise.all([
      listarBodegas(token, { page: 1, size: 200, activo: true }),
      listarProductos(token, { page: 1, size: 200, activo: true, aplica_inventario: true }),
    ]).then(([b, p]) => {
      setBodegas(b.data);
      setProductos(p.data);
    });
  }, [token, puntoActivo?.id]);

  useEffect(() => {
    void cargar();
  }, [cargar, puntoActivo?.id]);

  useEffect(() => {
    setPage(0);
  }, [productoIds, bodegaIds, tipo, periodo, desde, hasta, filtrosParam]);

  const columns = useMemo<GridColDef[]>(
    () => [
      { field: "codigo", headerName: "Lote", minWidth: 120 },
      { field: "tipo", headerName: "Tipo", minWidth: 130, valueGetter: (value) => etiquetaMovimiento(value) },
      { field: "bodegaNombre", headerName: "Bodega", minWidth: 140, valueGetter: (_v, row) => {
        const mov = row as MovimientoInventario;
        return mov.bodegaDestinoNombre ? `${mov.bodegaNombre} → ${mov.bodegaDestinoNombre}` : mov.bodegaNombre;
      } },
      {
        field: "lineas",
        headerName: "Productos",
        minWidth: 240,
        flex: 1.2,
        sortable: false,
        valueGetter: (value: MovimientoInventario["lineas"]) => resumenProductosMovimiento(value ?? []),
        renderCell: (params) => {
          const mov = params.row as MovimientoInventario;
          const completo = mov.lineas.map((linea) => linea.productoNombre || linea.productoCodigo).filter(Boolean).join(", ");
          return (
            <button
              type="button"
              title={completo}
              className="w-full truncate text-left text-primary hover:underline"
              onClick={() => setDetalle(mov)}
            >
              {resumenProductosMovimiento(mov.lineas)}
            </button>
          );
        },
      },
      { field: "creadoEn", headerName: "Fecha", minWidth: 150, valueGetter: (value) => formatoFecha(value) },
      { field: "nota", headerName: "Nota", minWidth: 160, sortable: false, valueGetter: (value) => value || "—" },
      {
        field: "comprobante",
        headerName: "COMPROBANTE",
        minWidth: 150,
        sortable: false,
        valueGetter: (value) => value || "—",
        renderCell: (params) => {
          const mov = params.row as MovimientoInventario;
          const href = enlaceComprobante(mov);
          if (!href) return <span>{params.value}</span>;
          return (
            <Link href={href} className="doc-link whitespace-nowrap" onClick={(event) => event.stopPropagation()}>
              {mov.comprobante}
            </Link>
          );
        },
      },
      { field: "terceroNombre", headerName: "CLIENTE / PROVEEDOR", minWidth: 170, valueGetter: (value) => value || "—" },
      { field: "usuarioNombre", headerName: "USUARIO", minWidth: 140, valueGetter: (value) => value || "—" },
      {
        field: "acciones",
        headerName: "Detalle",
        minWidth: 90,
        sortable: false,
        renderCell: (params) => (
          <Button variant="ghost" size="icon" onClick={() => setDetalle(params.row as MovimientoInventario)}>
            <Eye className="h-4 w-4" />
          </Button>
        ),
      },
    ],
    [],
  );

  async function guardarMovimiento(values: MovimientoFormValues) {
    setGuardando(true);
    setError(null);
    try {
      await registrarMovimiento(token, {
        tipo: values.tipo,
        bodega_id: values.bodega_id,
        bodega_destino_id: values.tipo === "TRANSFERENCIA" ? values.bodega_destino_id : null,
        nota: values.nota || null,
        observacion: values.observacion || null,
        items: values.items,
      });
      setDrawerMov(false);
      setExito("Movimiento registrado");
      await cargar();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo registrar el movimiento");
    } finally {
      setGuardando(false);
    }
  }

  async function guardarAjuste(values: AjusteFormValues) {
    setGuardando(true);
    setError(null);
    try {
      await registrarMovimiento(token, {
        tipo: "AJUSTE",
        bodega_id: values.bodega_id,
        tipo_ajuste: values.tipo_ajuste,
        nota: values.nota || null,
        items: values.items,
      });
      setDrawerAjuste(false);
      setExito("Ajuste registrado");
      await cargar();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo registrar el ajuste");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col space-y-4 sm:space-y-6 min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold flex items-center gap-2">
            <ArrowLeftRight className="h-7 w-7 text-primary" /> Movimientos de stock
          </h1>
          <p className="text-sm text-muted-foreground">Los productos de un mismo registro comparten un código de lote.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={async () => setReporte(await reporteMovimientos(token, filtros()))}>
            <FileText className="h-4 w-4 mr-2" /> Reporte
          </Button>
          <Button variant="outline" onClick={() => setDrawerAjuste(true)}>Ajuste</Button>
          <Button onClick={() => setDrawerMov(true)}><Plus className="h-4 w-4 mr-2" /> Nuevo movimiento</Button>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <div>
          <p className="mb-1 text-xs text-muted-foreground">Productos</p>
          <BuscadorMultiple
            opciones={productos.map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}`, extra: item.codigoBarras ?? undefined }))}
            valores={productoIds}
            onChange={setProductoIds}
            placeholder="Buscar código, nombre o barras"
          />
        </div>
        <div>
          <p className="mb-1 text-xs text-muted-foreground">Bodegas</p>
          <BuscadorMultiple
            opciones={bodegas.map((item) => ({ id: item.id, label: item.nombre }))}
            valores={bodegaIds}
            onChange={setBodegaIds}
            placeholder="Buscar bodega"
          />
        </div>
        <div>
          <p className="mb-1 text-xs text-muted-foreground">Tipo</p>
          <select className="flex h-10 w-full rounded-md border border-input px-3 text-sm bg-background" value={tipo} onChange={(event) => setTipo(event.target.value)}>
            <option value="all">Todos</option>
            {TIPOS_MOVIMIENTO.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </div>
        <div>
          <p className="mb-1 text-xs text-muted-foreground">Periodo</p>
          <select className="flex h-10 w-full rounded-md border border-input px-3 text-sm bg-background" value={periodo} onChange={(event) => setPeriodo(event.target.value as Periodo)}>
            <option value="mes">Mensual</option>
            <option value="trimestre">Trimestral</option>
            <option value="semestre">Semestral</option>
            <option value="anio">Anual</option>
            <option value="rango">Fechas específicas</option>
          </select>
        </div>
      </div>
      {periodo === "rango" && (
        <div className="flex gap-2">
          <Input type="date" value={desde} onChange={(event) => setDesde(event.target.value)} />
          <Input type="date" value={hasta} onChange={(event) => setHasta(event.target.value)} />
        </div>
      )}
      <div className="flex justify-end">
        <AdvancedFilterPopover fields={CAMPOS_AVANZADOS} conditions={condiciones} onChange={setCondiciones} />
      </div>
      <AdvancedFilterChips
        fields={CAMPOS_AVANZADOS}
        conditions={condiciones}
        onRemove={(index) => setCondiciones((actual) => actual.filter((_, i) => i !== index))}
      />
      {totalesMov && (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-1 rounded-lg border border-border bg-muted/40 px-4 py-2 text-sm font-semibold">
          <span>TOTAL INGRESOS: {formatearNumero(totalesMov.ingresos)}</span>
          <span>TOTAL SALIDAS: {formatearNumero(totalesMov.salidas)}</span>
        </div>
      )}

      {error && <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</div>}
      {exito && <div className="rounded-lg border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-primary">{exito}</div>}

      <MuiDataTable
        rows={movimientos}
        columns={columns}
        loading={cargando}
        page={page}
        pageSize={pageSize}
        rowCount={total}
        paginationMode="server"
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        storageKey="contbill.movimientos.columnas"
        showToolbar
        className="tabla-columnas-fijas"
        sortModel={modeloOrden}
        onSortModelChange={(model) => {
          setModeloOrden(model);
          setPage(0);
        }}
      />

      <MovimientoFormDrawer abierto={drawerMov} bodegas={bodegas} productos={productos} cargando={guardando} onClose={() => setDrawerMov(false)} onSubmit={guardarMovimiento} />
      <AjusteFormDrawer abierto={drawerAjuste} bodegas={bodegas} productos={productos} cargando={guardando} onClose={() => setDrawerAjuste(false)} onSubmit={guardarAjuste} />

      {detalle && (
        <Portal>
          <div className="fixed inset-0 z-[80] flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-black/50" onClick={() => setDetalle(null)} />
            <div className="relative max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-card p-6 shadow-elegant">
              <div className="flex justify-between mb-4">
                <div>
                  <h2 className="text-lg font-semibold">Detalle del movimiento</h2>
                  <p className="text-sm text-muted-foreground">Lote {detalle.codigo} · {etiquetaMovimiento(detalle.tipo)}</p>
                </div>
                <Button variant="ghost" onClick={() => setDetalle(null)}>Cerrar</Button>
              </div>
              <dl className="grid grid-cols-2 gap-3 text-sm mb-4">
                <div><dt className="text-muted-foreground">Fecha</dt><dd>{formatoFecha(detalle.creadoEn)}</dd></div>
                <div><dt className="text-muted-foreground">Bodega</dt><dd>{detalle.bodegaNombre}</dd></div>
                {detalle.bodegaDestinoNombre && <div><dt className="text-muted-foreground">Destino</dt><dd>{detalle.bodegaDestinoNombre}</dd></div>}
                {detalle.tipoAjuste && <div><dt className="text-muted-foreground">Ajuste</dt><dd>{detalle.tipoAjuste}</dd></div>}
                {detalle.nota && <div className="col-span-2"><dt className="text-muted-foreground">Nota</dt><dd>{detalle.nota}</dd></div>}
                {detalle.observacion && <div className="col-span-2"><dt className="text-muted-foreground">Observación</dt><dd>{detalle.observacion}</dd></div>}
                {detalle.comprobante && (
                  <div>
                    <dt className="text-muted-foreground">Comprobante</dt>
                    <dd>
                      {enlaceComprobante(detalle) ? (
                        <Link href={enlaceComprobante(detalle) ?? "#"} className="doc-link">{detalle.comprobante}</Link>
                      ) : (
                        detalle.comprobante
                      )}
                    </dd>
                  </div>
                )}
                {detalle.terceroNombre && <div><dt className="text-muted-foreground">Cliente / proveedor</dt><dd>{detalle.terceroNombre}</dd></div>}
                {detalle.usuarioNombre && <div><dt className="text-muted-foreground">Usuario</dt><dd>{detalle.usuarioNombre}</dd></div>}
                {detalle.motivo && <div className="col-span-2"><dt className="text-muted-foreground">Motivo</dt><dd>{detalle.motivo}</dd></div>}
                {detalle.movimientoReversadoId != null && (
                  <div className="col-span-2"><dt className="text-muted-foreground">Movimiento reversado</dt><dd>#{detalle.movimientoReversadoId}</dd></div>
                )}
              </dl>
              <table className="w-full text-sm">
                <thead><tr className="text-left text-muted-foreground"><th className="py-1">Producto</th><th>Cantidad</th><th>Stock origen</th><th>Stock destino</th></tr></thead>
                <tbody>
                  {detalle.lineas.map((linea) => (
                    <tr key={linea.productoId} className="border-t">
                      <td className="py-1">{linea.productoCodigo} · {linea.productoNombre}</td>
                      <td>{formatoCantidad(linea.cantidad)}</td>
                      <td>{formatoCantidad(linea.stockOrigenDespues)}</td>
                      <td>{linea.stockDestinoDespues != null ? formatoCantidad(linea.stockDestinoDespues) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Portal>
      )}

      {reporte && (
        <Portal>
          <div className="fixed inset-0 z-[80] flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-black/50" onClick={() => setReporte(null)} />
            <div className="relative max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white p-6 text-black">
              <div className="flex justify-between mb-4">
                <h2 className="text-lg font-semibold">Reporte de movimientos</h2>
                <div className="flex gap-2">
                  <Button
                    disabled={exportando}
                    onClick={async () => {
                      if (!reporteRef.current) return;
                      setExportando(true);
                      try {
                        await descargarElementoComoPdf(reporteRef.current, `movimientos-${puntoActivo?.nombre ?? "reporte"}`);
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "No se pudo generar el PDF");
                      } finally {
                        setExportando(false);
                      }
                    }}
                  >
                    {exportando ? "Generando PDF..." : "Descargar PDF"}
                  </Button>
                  <Button variant="outline" onClick={() => setReporte(null)}>Cerrar</Button>
                </div>
              </div>
              <div ref={reporteRef} className="bg-white text-black">
                <img src={logoEmpresa ?? "/logos/logo_injoe_web.png"} alt="Logo de la empresa" className="mb-4 h-16 max-w-[220px] object-contain object-left" crossOrigin="anonymous" />
                <h1 className="text-xl font-bold">Movimientos de stock</h1>
                <p className="text-sm mb-4">{new Date().toLocaleString("es-EC")}</p>
                {reporte.map((mov) => (
                  <section key={mov.id} className="mb-5">
                    <h3 className="font-semibold">{mov.codigo} · {etiquetaMovimiento(mov.tipo)} · {formatoFecha(mov.creadoEn)}</h3>
                    <p className="text-sm">{mov.bodegaDestinoNombre ? `${mov.bodegaNombre} → ${mov.bodegaDestinoNombre}` : mov.bodegaNombre}{mov.nota ? ` · ${mov.nota}` : ""}</p>
                    <table className="mt-2 w-full border-collapse text-xs">
                      <thead>
                        <tr className="border-b text-left">
                          <th className="py-1">Producto</th>
                          <th>Cant.</th>
                          <th>Stock origen</th>
                          <th>Stock destino</th>
                        </tr>
                      </thead>
                      <tbody>
                        {mov.lineas.map((linea) => (
                          <tr key={linea.productoId} className="border-b">
                            <td className="py-1">{linea.productoCodigo} · {linea.productoNombre}</td>
                            <td>{formatoCantidad(linea.cantidad)}</td>
                            <td>{formatoCantidad(linea.stockOrigenDespues)}</td>
                            <td>{linea.stockDestinoDespues != null ? formatoCantidad(linea.stockDestinoDespues) : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </section>
                ))}
              </div>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}
