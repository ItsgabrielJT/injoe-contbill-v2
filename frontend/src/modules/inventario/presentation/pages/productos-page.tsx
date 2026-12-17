"use client";

import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Boxes, FileText, Package, Plus, Truck, Warehouse, type LucideIcon } from "lucide-react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import {
  formatoCantidad,
  formatoPrecio,
  precioVentaFinal,
  type AlertaStock,
  type Bodega,
  type CategoriaProducto,
  type Existencia,
  type ItemKardex,
  type Producto,
  type TipoImpuesto,
} from "@/modules/inventario/domain/entities";
import { INVENTARIO_KEY } from "@/modules/inventario/domain/query-keys";
import {
  actualizarBodega,
  actualizarCategoria,
  actualizarProducto,
  crearBodega,
  crearCategoria,
  crearProducto,
  eliminarBodega,
  eliminarCategoria,
  eliminarProducto,
  listarAlertas,
  listarBodegas,
  listarCategorias,
  listarExistencias,
  listarKardex,
  listarProductos,
  type ProductoInput,
} from "@/modules/inventario/infrastructure/inventario-api";
import { BodegaFormModal, type BodegaFormValues } from "@/modules/inventario/presentation/modals/bodega-form-modal";
import { CategoriaFormModal, type CategoriaFormValues } from "@/modules/inventario/presentation/modals/categoria-form-modal";
import { ProductoFormModal, type ProductoFormValues } from "@/modules/inventario/presentation/modals/producto-form-modal";
import { ReporteProductosModal } from "@/modules/inventario/presentation/modals/reporte-productos-modal";
import { BodegasTableSection } from "@/modules/inventario/presentation/sections/bodegas-table-section";
import { CategoriasTableSection } from "@/modules/inventario/presentation/sections/categorias-table-section";
import { ProductoDetailDrawer } from "@/modules/inventario/presentation/sections/producto-detail-drawer";
import { ProductosTableSection } from "@/modules/inventario/presentation/sections/productos-table-section";
import { BuscadorMultiple } from "@/modules/inventario/presentation/components/buscador-select";
import { PreciosProveedorPanel } from "@/modules/proveedores";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { PageHeader } from "@/shared/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { listarTodasLasPaginas } from "@/shared/lib/listar-todas-las-paginas";
import { cn } from "@/shared/lib/utils";

type Tab = "productos" | "alertas" | "categorias" | "bodegas" | "proveedores";

const PESTANAS: { key: Tab; label: string; Icon: LucideIcon }[] = [
  { key: "productos", label: "Productos", Icon: Package },
  { key: "alertas", label: "Alertas", Icon: AlertTriangle },
  { key: "categorias", label: "Categorías", Icon: Boxes },
  { key: "bodegas", label: "Bodegas", Icon: Warehouse },
  { key: "proveedores", label: "Proveedores", Icon: Truck },
];

/** Página de PRODUCTOS: pestañas de productos, alertas, categorías, bodegas y proveedores. */
export function ProductosPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("productos");
  const [error, setError] = useState<string | null>(null);
  const [exito, setExito] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const [categorias, setCategorias] = useState<CategoriaProducto[]>([]);
  const [bodegas, setBodegas] = useState<Bodega[]>([]);
  const [alertas, setAlertas] = useState<AlertaStock[]>([]);

  const [modalProducto, setModalProducto] = useState(false);
  const [productoEdicion, setProductoEdicion] = useState<Producto | null>(null);
  const [productoEliminar, setProductoEliminar] = useState<Producto | null>(null);

  const [modalCategoria, setModalCategoria] = useState(false);
  const [categoriaEdicion, setCategoriaEdicion] = useState<CategoriaProducto | null>(null);
  const [categoriaEliminar, setCategoriaEliminar] = useState<CategoriaProducto | null>(null);

  const [modalBodega, setModalBodega] = useState(false);
  const [bodegaEdicion, setBodegaEdicion] = useState<Bodega | null>(null);
  const [bodegaEliminar, setBodegaEliminar] = useState<Bodega | null>(null);

  const [reporteAbierto, setReporteAbierto] = useState(false);

  const [detalle, setDetalle] = useState<Producto | null>(null);
  const [existencias, setExistencias] = useState<Existencia[]>([]);
  const [kardex, setKardex] = useState<ItemKardex[]>([]);
  const [bodegaKardex, setBodegaKardex] = useState<number | "all">("all");

  const [catalogoCostos, setCatalogoCostos] = useState<Producto[]>([]);
  const [idsCostos, setIdsCostos] = useState<number[]>([]);

  const cargarMaestros = useCallback(async () => {
    if (!token) return;
    const [cats, bodes] = await Promise.all([
      listarTodasLasPaginas((page, size) => listarCategorias(token, { page, size })),
      listarTodasLasPaginas((page, size) => listarBodegas(token, { page, size })),
    ]);
    setCategorias(cats);
    setBodegas(bodes);
  }, [token]);

  const cargarAlertas = useCallback(async () => {
    if (!token) return;
    setAlertas(await listarAlertas(token));
  }, [token]);

  useEffect(() => {
    void cargarMaestros();
  }, [cargarMaestros, puntoActivo?.id]);

  useEffect(() => {
    if (tab === "alertas") {
      void cargarAlertas();
    }
  }, [cargarAlertas, tab, puntoActivo?.id]);

  useEffect(() => {
    if (tab !== "proveedores" || !token) return;
    void listarTodasLasPaginas((page, size) => listarProductos(token, { page, size, activo: true }))
      .then((data) => setCatalogoCostos(data))
      .catch((err) => setError(err instanceof ApiError ? err.message : "No se pudieron cargar los productos"));
  }, [tab, token, puntoActivo?.id]);

  function refrescarProductos() {
    return queryClient.invalidateQueries({ queryKey: [INVENTARIO_KEY, "productos"] });
  }

  function refrescarCategorias() {
    return queryClient.invalidateQueries({ queryKey: [INVENTARIO_KEY, "categorias"] });
  }

  function refrescarBodegas() {
    return queryClient.invalidateQueries({ queryKey: [INVENTARIO_KEY, "bodegas"] });
  }

  async function guardarProducto(values: ProductoFormValues) {
    setGuardando(true);
    setError(null);
    try {
      const precio = precioVentaFinal(Number(values.precio_base), values.incluye_iva, values.tipo_impuesto as TipoImpuesto, values.aplica_iva);
      const body: ProductoInput = {
        codigo: values.codigo.trim().toUpperCase(),
        nombre: values.nombre.trim(),
        categoria_id: values.categoria_id,
        precio_venta: precio,
        tipo_impuesto: values.tipo_impuesto as TipoImpuesto,
        codigo_barras: values.codigo_barras.trim() || null,
        descripcion: values.descripcion.trim() || null,
        aplica_iva: values.aplica_iva,
        aplica_inventario: values.aplica_inventario,
        stock_minimo: Number(values.stock_minimo || 0),
        stock_maximo: values.stock_maximo ?? null,
        unidad_medida: values.unidad_medida || "UN",
        peso: values.peso ?? null,
        activo: values.activo,
        stock_inicial:
          !productoEdicion && values.aplica_inventario && values.registrar_stock && values.bodega_id
            ? { bodega_id: values.bodega_id, cantidad: Number(values.cantidad_inicial) }
            : null,
      };
      if (productoEdicion) {
        await actualizarProducto(token, productoEdicion.id, body);
        setExito("Producto actualizado");
        setDetalle(null);
      } else {
        await crearProducto(token, body);
        setExito("Producto registrado");
      }
      setModalProducto(false);
      setProductoEdicion(null);
      await Promise.all([refrescarProductos(), cargarMaestros()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar el producto");
    } finally {
      setGuardando(false);
    }
  }

  async function abrirDetalle(producto: Producto) {
    setDetalle(producto);
    setBodegaKardex("all");
    try {
      const [ex, kx] = await Promise.all([listarExistencias(token, producto.id), listarKardex(token, producto.id)]);
      setExistencias(ex);
      setKardex(kx);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cargar el detalle del producto");
    }
  }

  function editarProducto(producto: Producto) {
    setDetalle(null);
    setProductoEdicion(producto);
    setModalProducto(true);
  }

  async function confirmarEliminarProducto() {
    if (!productoEliminar) return;
    try {
      await eliminarProducto(token, productoEliminar.id);
      setProductoEliminar(null);
      setDetalle(null);
      setExito("Producto eliminado");
      await refrescarProductos();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo eliminar");
    }
  }

  async function guardarCategoria(values: CategoriaFormValues) {
    setGuardando(true);
    try {
      if (categoriaEdicion) await actualizarCategoria(token, categoriaEdicion.id, values);
      else await crearCategoria(token, values);
      setModalCategoria(false);
      setExito("Categoría guardada");
      await Promise.all([refrescarCategorias(), cargarMaestros()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar la categoría");
    } finally {
      setGuardando(false);
    }
  }

  async function confirmarEliminarCategoria() {
    if (!categoriaEliminar) return;
    try {
      await eliminarCategoria(token, categoriaEliminar.id);
      setCategoriaEliminar(null);
      setExito("Categoría eliminada");
      await Promise.all([refrescarCategorias(), cargarMaestros()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo eliminar");
    }
  }

  async function guardarBodega(values: BodegaFormValues) {
    setGuardando(true);
    try {
      if (bodegaEdicion) await actualizarBodega(token, bodegaEdicion.id, values);
      else await crearBodega(token, values);
      setModalBodega(false);
      setExito("Bodega guardada");
      await Promise.all([refrescarBodegas(), cargarMaestros()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar la bodega");
    } finally {
      setGuardando(false);
    }
  }

  async function confirmarEliminarBodega() {
    if (!bodegaEliminar) return;
    try {
      await eliminarBodega(token, bodegaEliminar.id);
      setBodegaEliminar(null);
      setExito("Bodega eliminada");
      await Promise.all([refrescarBodegas(), cargarMaestros()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo eliminar");
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Productos" description="Crea categorías y bodegas antes de registrar productos." />

      <Tabs value={tab} onValueChange={(valor) => setTab(valor as Tab)} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList className="h-auto flex-wrap justify-start">
          {PESTANAS.map(({ key, label, Icon }) => (
            <TabsTrigger key={key} value={key} className="gap-2">
              <Icon className="h-4 w-4" aria-hidden="true" />
              {label}
            </TabsTrigger>
          ))}
        </TabsList>

        {error && <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</div>}
        {exito && <div className="rounded-lg border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-primary">{exito}</div>}

        <TabsContent value="productos" className="flex min-h-0 flex-1 flex-col pt-2">
          <ProductosTableSection
            onAbrir={(producto) => void abrirDetalle(producto)}
            toolbarActions={
              <>
                <AppButton variant="outline" leftIcon={<FileText className="h-4 w-4" />} onClick={() => setReporteAbierto(true)}>
                  Reporte
                </AppButton>
                <AppButton
                  leftIcon={<Plus className="h-4 w-4" />}
                  onClick={() => {
                    setProductoEdicion(null);
                    setModalProducto(true);
                  }}
                >
                  Nuevo producto
                </AppButton>
              </>
            }
          />
        </TabsContent>

        <TabsContent value="alertas" className="flex min-h-0 flex-1 flex-col pt-2">
          <div className="grid gap-3">
            {alertas.length === 0 && <p className="text-sm text-muted-foreground">No hay productos bajo el stock mínimo.</p>}
            {alertas.map((alerta) => (
              <div
                key={alerta.productoId}
                className={cn(
                  "rounded-lg border px-4 py-3",
                  alerta.severidad === "critical" ? "border-destructive/40 bg-destructive/10" : "border-amber-500/40 bg-amber-500/10",
                )}
              >
                <p className="font-medium">{alerta.nombre} <span className="text-muted-foreground">({alerta.codigo})</span></p>
                <p className="text-sm">
                  Stock {formatoCantidad(alerta.stockTotal)} / mínimo {formatoCantidad(alerta.stockMinimo)} — {alerta.severidad === "critical" ? "Crítico" : "Stock bajo"}
                </p>
              </div>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="categorias" className="flex min-h-0 flex-1 flex-col pt-2">
          <CategoriasTableSection
            toolbarActions={
              <AppButton
                leftIcon={<Plus className="h-4 w-4" />}
                onClick={() => {
                  setCategoriaEdicion(null);
                  setModalCategoria(true);
                }}
              >
                Nueva categoría
              </AppButton>
            }
            onEditar={(categoria) => {
              setCategoriaEdicion(categoria);
              setModalCategoria(true);
            }}
            onEliminar={(categoria) => setCategoriaEliminar(categoria)}
          />
        </TabsContent>

        <TabsContent value="bodegas" className="flex min-h-0 flex-1 flex-col pt-2">
          <BodegasTableSection
            toolbarActions={
              <AppButton
                leftIcon={<Plus className="h-4 w-4" />}
                onClick={() => {
                  setBodegaEdicion(null);
                  setModalBodega(true);
                }}
              >
                Nueva bodega
              </AppButton>
            }
            onEditar={(bodega) => {
              setBodegaEdicion(bodega);
              setModalBodega(true);
            }}
            onEliminar={(bodega) => setBodegaEliminar(bodega)}
          />
        </TabsContent>

        <TabsContent value="proveedores" className="flex min-h-0 flex-1 flex-col pt-2">
          <div className="space-y-4">
            <div className="max-w-xl">
              <p className="mb-1 text-sm font-medium">Productos</p>
              <BuscadorMultiple
                opciones={catalogoCostos.map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}`, extra: formatoPrecio(item.precioVenta) }))}
                valores={idsCostos}
                onChange={setIdsCostos}
                placeholder="Buscar y agregar productos para ver sus costos"
              />
            </div>
            <PreciosProveedorPanel
              token={token}
              tipo="producto"
              items={idsCostos
                .map((id) => catalogoCostos.find((item) => item.id === id))
                .filter((item): item is Producto => Boolean(item))
                .map((item) => ({ id: item.id, label: `${item.codigo} · ${item.nombre}` }))}
            />
          </div>
        </TabsContent>
      </Tabs>

      <ProductoDetailDrawer
        producto={detalle}
        existencias={existencias}
        kardex={kardex}
        bodegaKardex={bodegaKardex}
        onBodegaKardexChange={setBodegaKardex}
        onCerrar={() => setDetalle(null)}
        onEditar={editarProducto}
        onEliminar={(producto) => setProductoEliminar(producto)}
        onError={setError}
      />

      <ProductoFormModal
        abierto={modalProducto}
        producto={productoEdicion}
        categorias={categorias}
        bodegas={bodegas}
        cargando={guardando}
        onClose={() => setModalProducto(false)}
        onSubmit={guardarProducto}
      />
      <CategoriaFormModal
        abierto={modalCategoria}
        categoria={categoriaEdicion}
        cargando={guardando}
        onClose={() => setModalCategoria(false)}
        onSubmit={guardarCategoria}
      />
      <BodegaFormModal
        abierto={modalBodega}
        bodega={bodegaEdicion}
        cargando={guardando}
        onClose={() => setModalBodega(false)}
        onSubmit={guardarBodega}
      />

      <AppConfirmDialog
        open={Boolean(productoEliminar)}
        onOpenChange={(abierto) => {
          if (!abierto) setProductoEliminar(null);
        }}
        title="Eliminar producto"
        description="Solo se puede eliminar si no tiene movimientos."
        confirmLabel="Eliminar"
        tone="danger"
        onConfirm={() => void confirmarEliminarProducto()}
      />
      <AppConfirmDialog
        open={Boolean(categoriaEliminar)}
        onOpenChange={(abierto) => {
          if (!abierto) setCategoriaEliminar(null);
        }}
        title="Eliminar categoría"
        description="Esta acción no se puede deshacer."
        confirmLabel="Eliminar"
        tone="danger"
        onConfirm={() => void confirmarEliminarCategoria()}
      />
      <AppConfirmDialog
        open={Boolean(bodegaEliminar)}
        onOpenChange={(abierto) => {
          if (!abierto) setBodegaEliminar(null);
        }}
        title="Eliminar bodega"
        description="Esta acción no se puede deshacer."
        confirmLabel="Eliminar"
        tone="danger"
        onConfirm={() => void confirmarEliminarBodega()}
      />

      <ReporteProductosModal
        abierto={reporteAbierto}
        onCerrar={() => setReporteAbierto(false)}
        token={token}
        puntoNombre={puntoActivo?.nombre}
        bodegas={bodegas}
        onError={setError}
      />
    </div>
  );
}
