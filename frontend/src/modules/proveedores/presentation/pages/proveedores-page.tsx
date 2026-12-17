"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import type { GridColDef, GridSortModel } from "@mui/x-data-grid";
import { ordenServidor } from "@/shared/lib/orden-servidor";
import { Pencil, Plus, Search, Trash2, Truck } from "lucide-react";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { Proveedor, ProveedorInput } from "@/modules/proveedores/domain/entities";
import {
  actualizarProveedor,
  cambiarEstadoProveedor,
  crearProveedor,
  eliminarProveedor,
  listarProveedores,
} from "@/modules/proveedores/infrastructure/proveedores-api";
import { ProveedorFormDrawer, type ProveedorFormValues } from "@/modules/proveedores/presentation/forms/proveedor-form-drawer";
import { ProveedorDetailDrawer } from "@/modules/proveedores/presentation/components/proveedor-detail-drawer";
import { ConfirmDialog } from "@/shared/components/ConfirmDialog";
import { MuiDataTable } from "@/shared/components/MuiDataTable";
import {
  AdvancedFilterChips,
  AdvancedFilterPopover,
  serializeConditions,
  type AdvancedFilterCondition,
  type AdvancedFilterField,
} from "@/shared/components/data-table/advanced-filter";
import { Button } from "@/shared/components/ui/button";
import { Input } from "@/shared/components/ui/input";
import { ApiError } from "@/shared/infrastructure/http/http-error";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { GruposProveedorPanel, gruposProveedorApi, useListaCatalogo } from "@/modules/catalogos";

/** Campo de la columna MUI -> campo de la lista blanca del backend (orden del servidor). */
const MAPA_ORDEN: Record<string, string> = {
  identificacion: "identificacion",
  nombres: "nombres",
  telefono: "telefono",
  correo: "correo",
  activo: "activo",
};

const CAMPOS_AVANZADOS_BASE: AdvancedFilterField[] = [
  { key: "identificacion", label: "RUC / CÉDULA", type: "text" },
  { key: "nombres", label: "NOMBRE", type: "text" },
  { key: "razon_social", label: "RAZÓN SOCIAL", type: "text" },
  {
    key: "tipo_persona",
    label: "TIPO DE PERSONA",
    type: "enum",
    options: [
      { value: "PERSONA_NATURAL", label: "PERSONA NATURAL" },
      { value: "PERSONA_JURIDICA", label: "PERSONA JURÍDICA" },
    ],
  },
  { key: "direccion", label: "DIRECCIÓN", type: "text" },
  { key: "telefono", label: "TELÉFONO", type: "text" },
  { key: "correo", label: "CORREO", type: "text" },
  {
    key: "activo",
    label: "ACTIVO",
    type: "enum",
    options: [
      { value: "SI", label: "SI", tone: "success" },
      { value: "NO", label: "NO", tone: "neutral" },
    ],
  },
  { key: "creado_en", label: "CREADO EN", type: "date" },
  { key: "actualizado_en", label: "ACTUALIZADO EN", type: "date" },
];

export function ProveedoresPage() {
  const { sesion, puntoActivo } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const [rows, setRows] = useState<Proveedor[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [estado, setEstado] = useState("all");
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exito, setExito] = useState<string | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [edicion, setEdicion] = useState<Proveedor | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [eliminar, setEliminar] = useState<Proveedor | null>(null);
  const [pestana, setPestana] = useState<"proveedores" | "grupos">("proveedores");
  const [detalle, setDetalle] = useState<Proveedor | null>(null);
  const [cambiandoEstado, setCambiandoEstado] = useState(false);
  const [condiciones, setCondiciones] = useState<AdvancedFilterCondition[]>([]);
  // El selector de GRUPO manda opciones de texto; el filtro viaja con el id como number (lo tipa el backend).
  const filtrosParam = useMemo(
    () =>
      serializeConditions(
        condiciones.map((cond) => {
          if (cond.field !== "grupo_proveedor_id" || cond.value === undefined) return cond;
          const value = Array.isArray(cond.value) ? cond.value.map(Number) : Number(cond.value);
          return { ...cond, value };
        }),
      ),
    [condiciones],
  );
  const [modeloOrden, setModeloOrden] = useState<GridSortModel>([]);
  const ordenParam = useMemo(() => ordenServidor(modeloOrden, MAPA_ORDEN), [modeloOrden]);
  const grupos = useListaCatalogo(gruposProveedorApi, true);
  const opcionesGrupos = useMemo(
    () => (grupos.data ?? []).map((grupo) => ({ value: grupo.id, label: grupo.nombre })),
    [grupos.data],
  );
  const camposAvanzados = useMemo<AdvancedFilterField[]>(
    () => [
      ...CAMPOS_AVANZADOS_BASE.slice(0, 8),
      {
        key: "grupo_proveedor_id",
        label: "GRUPO DE PROVEEDOR",
        type: "enum",
        options: opcionesGrupos.map((grupo) => ({ value: String(grupo.value), label: grupo.label })),
      },
      ...CAMPOS_AVANZADOS_BASE.slice(8),
    ],
    [opcionesGrupos],
  );

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search), 400);
    return () => clearTimeout(timer);
  }, [search]);

  const cargar = useCallback(async () => {
    if (!token) return;
    setCargando(true);
    setError(null);
    try {
      const respuesta = await listarProveedores(token, {
        page: page + 1,
        size: pageSize,
        search: debounced || undefined,
        activo: estado === "all" ? undefined : estado === "active",
        filters: filtrosParam,
        sort: ordenParam,
      });
      setRows(respuesta.data);
      setTotal(respuesta.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudieron cargar los proveedores");
    } finally {
      setCargando(false);
    }
  }, [debounced, estado, filtrosParam, ordenParam, page, pageSize, token]);

  useEffect(() => {
    void cargar();
  }, [cargar, puntoActivo?.id]);

  useEffect(() => {
    setPage(0);
  }, [debounced, estado, filtrosParam]);

  const columns = useMemo<GridColDef[]>(() => [
    { field: "identificacion", headerName: "RUC / Cédula", flex: 0.8, minWidth: 130 },
    { field: "nombres", headerName: "Nombre", flex: 1.2, minWidth: 180 },
    {
      field: "grupoProveedorNombre",
      headerName: "GRUPO",
      sortable: false,
      flex: 0.8,
      minWidth: 140,
      valueGetter: (_v, row) => row.grupoProveedorNombre ?? "",
    },
    { field: "telefono", headerName: "Teléfono", flex: 0.7, minWidth: 120 },
    { field: "correo", headerName: "Correo", flex: 1, minWidth: 160 },
    {
      field: "activo",
      headerName: "Estado",
      width: 110,
      valueGetter: (_v, row) => (row.activo ? "Activo" : "Inactivo"),
      renderCell: ({ value }) => (
        <span className={value === "Activo" ? "chip chip--success" : "chip chip--neutral"}>{value}</span>
      ),
    },
    {
      field: "acciones",
      headerName: "",
      width: 110,
      sortable: false,
      filterable: false,
      renderCell: ({ row }) => (
        <div className="flex gap-1" onClick={(event) => event.stopPropagation()}>
          <Button size="icon" variant="ghost" onClick={() => { setEdicion(row); setDrawer(true); }}><Pencil className="h-4 w-4" /></Button>
          <Button size="icon" variant="ghost" onClick={() => setEliminar(row)}><Trash2 className="h-4 w-4" /></Button>
        </div>
      ),
    },
  ], []);

  async function guardar(values: ProveedorFormValues) {
    setGuardando(true);
    setError(null);
    try {
      const body: ProveedorInput = {
        identificacion: values.identificacion,
        nombres: values.nombres,
        tipo_persona: values.tipo_persona,
        razon_social: values.razon_social || null,
        direccion: values.direccion || null,
        telefono: values.telefono || null,
        correo: values.correo || null,
        direccion_fiscal: values.direccion_fiscal || null,
        telefono_fiscal: values.telefono_fiscal || null,
        correo_fiscal: values.correo_fiscal || null,
        notas: values.notas || null,
        activo: values.activo,
        grupo_proveedor_id: values.grupo_proveedor_id,
      };
      if (edicion) {
        await actualizarProveedor(token, edicion.id, body);
        setExito("Proveedor actualizado");
      } else {
        await crearProveedor(token, body);
        setExito("Proveedor creado");
      }
      setDrawer(false);
      setEdicion(null);
      await cargar();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar el proveedor");
    } finally {
      setGuardando(false);
    }
  }

  function abrirEdicion(proveedor: Proveedor) {
    setDetalle(null);
    setEdicion(proveedor);
    setDrawer(true);
  }

  async function alternarEstado(proveedor: Proveedor) {
    setCambiandoEstado(true);
    setError(null);
    try {
      const actualizado = await cambiarEstadoProveedor(token, proveedor.id, !proveedor.activo);
      setExito(actualizado.activo ? "Proveedor activado" : "Proveedor desactivado");
      setDetalle(actualizado);
      await cargar();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cambiar el estado del proveedor");
    } finally {
      setCambiandoEstado(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold flex items-center gap-2"><Truck className="h-6 w-6 text-primary" /> Proveedores</h1>
          <p className="text-sm text-muted-foreground">Maestro de compras. El RUC y el nombre bastan para registrar.</p>
        </div>
        {pestana === "proveedores" ? (
          <Button onClick={() => { setEdicion(null); setDrawer(true); }}><Plus className="h-4 w-4 mr-2" /> Nuevo proveedor</Button>
        ) : null}
      </div>
      {error && <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</div>}
      {exito && <div className="rounded-lg border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-primary">{exito}</div>}
      <Tabs value={pestana} onValueChange={(valor) => setPestana(valor === "grupos" ? "grupos" : "proveedores")} className="flex flex-col gap-6">
        <TabsList>
          <TabsTrigger value="proveedores">PROVEEDORES</TabsTrigger>
          <TabsTrigger value="grupos">GRUPOS DE PROVEEDOR</TabsTrigger>
        </TabsList>
        <TabsContent value="proveedores" className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative w-full sm:max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Buscar por RUC, nombre o correo" className="pl-10" />
        </div>
        <select className="flex h-10 rounded-md border border-input px-3 text-sm bg-background sm:w-44" value={estado} onChange={(event) => setEstado(event.target.value)}>
          <option value="all">Todos</option>
          <option value="active">Activo</option>
          <option value="inactive">Inactivo</option>
        </select>
        <AdvancedFilterPopover fields={camposAvanzados} conditions={condiciones} onChange={setCondiciones} />
      </div>
      <AdvancedFilterChips
        fields={camposAvanzados}
        conditions={condiciones}
        onRemove={(index) => setCondiciones((actual) => actual.filter((_, i) => i !== index))}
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
        storageKey="contbill.proveedores.columnas"
        showToolbar
        className="tabla-columnas-fijas"
        sortModel={modeloOrden}
        onSortModelChange={(model) => {
          setModeloOrden(model);
          setPage(0);
        }}
        onRowClick={(row) => setDetalle(row as Proveedor)}
      />
        </TabsContent>
        <TabsContent value="grupos">
          <Suspense fallback={null}>
            <GruposProveedorPanel />
          </Suspense>
        </TabsContent>
      </Tabs>
      <ProveedorDetailDrawer
        proveedor={detalle}
        cambiandoEstado={cambiandoEstado}
        onCerrar={() => setDetalle(null)}
        onEditar={abrirEdicion}
        onCambiarEstado={(proveedor) => void alternarEstado(proveedor)}
        onEliminar={(proveedor) => {
          setDetalle(null);
          setEliminar(proveedor);
        }}
      />
      <ProveedorFormDrawer
        abierto={drawer}
        proveedor={edicion}
        grupos={opcionesGrupos}
        cargando={guardando}
        onClose={() => setDrawer(false)}
        onSubmit={guardar}
      />
      <ConfirmDialog
        open={Boolean(eliminar)}
        title="Eliminar proveedor"
        description={eliminar ? `¿Eliminar a ${eliminar.nombres}?` : ""}
        onClose={() => setEliminar(null)}
        onConfirm={async () => {
          if (!eliminar) return;
          try {
            await eliminarProveedor(token, eliminar.id);
            setEliminar(null);
            await cargar();
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "No se pudo eliminar");
            setEliminar(null);
          }
        }}
      />
    </div>
  );
}
