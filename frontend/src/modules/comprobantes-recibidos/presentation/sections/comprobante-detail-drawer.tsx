"use client";

import { useState, type ReactNode } from "react";
import { AppButton } from "@/shared/components/app-button";
import { AppDrawer } from "@/shared/components/app-drawer";
import { DocumentStatusChip } from "@/shared/components/document-status-chip";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Skeleton } from "@/shared/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { formatearDinero, formatearFecha } from "@/shared/lib/formato";
import type { ComprobanteDetalle, ComprobanteItem } from "../../domain/entities";
import { ESTADO_COMPROBANTE_INFO } from "../../domain/labels";
import { useComprobanteDetalle, useReconsultarXml } from "../hooks/use-comprobantes";
import { useHomologacion } from "../hooks/use-homologacion";
import { HomologarBatchModal } from "../modals/homologar-batch-modal";
import { HomologarItemModal } from "../modals/homologar-item-modal";
import { ProveedorEdicionModal } from "../modals/proveedor-edicion-modal";
import { ProveedorRegistroModal } from "../modals/proveedor-registro-modal";
import { mensajeError } from "../errors";

export interface ComprobanteDetailDrawerProps {
  id: number | null;
  open: boolean;
  onClose: () => void;
}

type Pestana = "items" | "homologados";

/** Detalle de un comprobante: cabecera, proveedor, totales, ítems (homologación) y homologados. */
export function ComprobanteDetailDrawer({ id, open, onClose }: Readonly<ComprobanteDetailDrawerProps>) {
  const detalle = useComprobanteDetalle(open ? id : null);
  const reconsultar = useReconsultarXml();
  const [pestana, setPestana] = useState<Pestana>("items");
  const [seleccionados, setSeleccionados] = useState<ReadonlySet<number>>(() => new Set());
  const [itemUnico, setItemUnico] = useState<ComprobanteItem | null>(null);
  const [loteAbierto, setLoteAbierto] = useState(false);
  const [proveedorAbierto, setProveedorAbierto] = useState(false);
  const [editarProveedorAbierto, setEditarProveedorAbierto] = useState(false);

  const data = detalle.data;

  function alternarItem(itemId: number) {
    setSeleccionados((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(itemId)) siguiente.delete(itemId);
      else siguiente.add(itemId);
      return siguiente;
    });
  }

  return (
    <AppDrawer open={open} onOpenChange={(siguiente) => !siguiente && onClose()} title="Comprobante recibido" description={data?.numeroAutorizacion} width="xl">
      {detalle.isPending && open ? (
        <div className="flex flex-col gap-3" aria-busy="true">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      ) : null}
      {detalle.isError ? (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{mensajeError(detalle.error)}</AlertDescription>
        </Alert>
      ) : null}

      {data ? (
        <div className="flex flex-col gap-5">
          <Cabecera detalle={data} />

          <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Bloque titulo="Proveedor">
              <Dato etiqueta="RUC emisor" valor={data.rucEmisor} />
              <Dato etiqueta="Razón social" valor={data.razonSocialEmisor} />
              <div className="flex items-center justify-between gap-2">
                <span className={data.esProveedor ? "chip chip--info" : "chip chip--danger"}>
                  {data.esProveedor ? "Registrado" : "No registrado"}
                </span>
                {data.esProveedor ? (
                  <AppButton size="sm" variant="outline" onClick={() => setEditarProveedorAbierto(true)}>
                    Editar proveedor
                  </AppButton>
                ) : (
                  <AppButton size="sm" variant="outline" onClick={() => setProveedorAbierto(true)}>
                    Registrar proveedor
                  </AppButton>
                )}
              </div>
            </Bloque>
            <Bloque titulo="Totales">
              <Dato etiqueta="Valor sin impuestos" valor={formatearDinero(data.valorSinImpuestos)} />
              <Dato etiqueta="Impuestos" valor={formatearDinero(data.impuestos)} />
              <Dato etiqueta="Importe total" valor={formatearDinero(data.importeTotal)} destacado />
            </Bloque>
            <Bloque titulo="Acciones">
              {!data.tieneXml ? (
                <>
                  <p className="text-xs text-muted-foreground">
                    Este comprobante no tiene XML guardado. Vuelve a consultarlo en el SRI para completar sus datos.
                  </p>
                  <AppButton
                    size="sm"
                    variant="outline"
                    loading={reconsultar.isPending}
                    onClick={() => reconsultar.mutate(data.id)}
                  >
                    Volver a consultar XML
                  </AppButton>
                </>
              ) : (
                <p className="text-xs text-muted-foreground">Sin acciones pendientes.</p>
              )}
            </Bloque>
          </section>

          <Tabs value={pestana} onValueChange={(siguiente) => setPestana(siguiente as Pestana)} className="flex flex-col gap-3">
            <TabsList>
              <TabsTrigger value="items">Ítems</TabsTrigger>
              <TabsTrigger value="homologados">Homologados</TabsTrigger>
            </TabsList>

            <TabsContent value="items" className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs text-muted-foreground">{seleccionados.size} seleccionados</span>
                <AppButton
                  size="sm"
                  variant="outline"
                  disabled={seleccionados.size === 0 || data.estado === "REGISTRADO"}
                  onClick={() => setLoteAbierto(true)}
                >
                  Homologar seleccionados
                </AppButton>
              </div>
              <TablaItems
                detalle={data}
                seleccionados={seleccionados}
                onAlternar={alternarItem}
                onHomologar={setItemUnico}
              />
            </TabsContent>

            <TabsContent value="homologados" className="flex flex-col gap-4">
              <Homologados detalle={data} />
            </TabsContent>
          </Tabs>

          {itemUnico ? (
            <HomologarItemModal
              key={itemUnico.id}
              open
              comprobanteId={data.id}
              item={itemUnico}
              onClose={() => setItemUnico(null)}
            />
          ) : null}
          {loteAbierto ? (
            <HomologarBatchModal
              open
              comprobanteId={data.id}
              items={data.items.filter((item) => seleccionados.has(item.id))}
              onClose={() => setLoteAbierto(false)}
              onDone={() => setSeleccionados(new Set())}
            />
          ) : null}
          {editarProveedorAbierto && data.proveedorId !== null ? (
            <ProveedorEdicionModal
              proveedorId={data.proveedorId}
              identificacion={data.rucEmisor}
              onClose={() => setEditarProveedorAbierto(false)}
            />
          ) : null}
          {proveedorAbierto ? (
            <ProveedorRegistroModal
              open
              identificacion={data.rucEmisor}
              razonSocial={data.razonSocialEmisor}
              onClose={() => setProveedorAbierto(false)}
            />
          ) : null}
        </div>
      ) : null}
    </AppDrawer>
  );
}

function Cabecera({ detalle }: Readonly<{ detalle: ComprobanteDetalle }>) {
  const estado = ESTADO_COMPROBANTE_INFO[detalle.estado];
  return (
    <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
      <Dato etiqueta="N° documento" valor={detalle.numeroDocumento} />
      <Dato etiqueta="N° autorización" valor={detalle.numeroAutorizacion} />
      <Dato etiqueta="Fecha de emisión" valor={formatearFecha(detalle.fechaEmision)} />
      <div className="flex flex-col gap-1">
        <span className="text-xs text-muted-foreground">Estado</span>
        <DocumentStatusChip tone={estado.tone} label={estado.label} />
      </div>
      <Dato etiqueta="Tipo de compra" valor={detalle.tipoCompra} />
      <Dato etiqueta="Identificación receptor" valor={detalle.identificacionReceptor} />
      <Dato etiqueta="Homologados" valor={`${detalle.homologados}/${detalle.totalItems}`} />
      <Dato etiqueta="Cargado por" valor={detalle.creadoPorNombre} />
    </section>
  );
}

function Bloque({ titulo, children }: Readonly<{ titulo: string; children: ReactNode }>) {
  return (
    <div className="flex flex-col gap-2 rounded-xl border border-border p-4">
      <span className="text-sm font-semibold">{titulo}</span>
      {children}
    </div>
  );
}

function Dato({ etiqueta, valor, destacado = false }: Readonly<{ etiqueta: string; valor: string | null | undefined; destacado?: boolean }>) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <span className="text-xs text-muted-foreground">{etiqueta}</span>
      <span className={`break-words uppercase ${destacado ? "text-base font-semibold" : "text-sm"}`}>{valor || "—"}</span>
    </div>
  );
}

interface TablaItemsProps {
  detalle: ComprobanteDetalle;
  seleccionados: ReadonlySet<number>;
  onAlternar: (itemId: number) => void;
  onHomologar: (item: ComprobanteItem) => void;
}

/** Ítems con los campos del XML, selección, homologación por fila y deshacer mientras no esté REGISTRADO. */
function TablaItems({ detalle, seleccionados, onAlternar, onHomologar }: Readonly<TablaItemsProps>) {
  const { deshacer } = useHomologacion();
  const editable = detalle.estado !== "REGISTRADO";

  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-10" />
            <TableHead>CÓDIGO PRINCIPAL</TableHead>
            <TableHead>CÓDIGO AUXILIAR</TableHead>
            <TableHead>DESCRIPCIÓN</TableHead>
            <TableHead className="text-right">CANTIDAD</TableHead>
            <TableHead className="text-right">PRECIO UNITARIO</TableHead>
            <TableHead className="text-right">DESCUENTO</TableHead>
            <TableHead className="text-right">PRECIO SIN IMPUESTO</TableHead>
            <TableHead className="text-right">TARIFA IVA</TableHead>
            <TableHead className="text-right">IVA</TableHead>
            <TableHead>CÓDIGO IMPUESTO</TableHead>
            <TableHead>DETALLES ADICIONALES</TableHead>
            <TableHead>HOMOLOGACIÓN</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {detalle.items.map((item) => {
            const homologado = item.homologado;
            const nombreHomologado = item.productoId !== null ? item.productoNombre : item.servicioNombre;
            return (
              <TableRow key={item.id}>
                <TableCell>
                  <Checkbox
                    checked={seleccionados.has(item.id)}
                    onCheckedChange={() => onAlternar(item.id)}
                    aria-label={`Seleccionar ítem ${item.numeroLinea ?? item.id}`}
                  />
                </TableCell>
                <TableCell className="uppercase">{item.codigoPrincipal ?? "—"}</TableCell>
                <TableCell className="uppercase">{item.codigoAuxiliar ?? "—"}</TableCell>
                <TableCell className="min-w-64 uppercase">{item.descripcion}</TableCell>
                <TableCell className="text-right">{item.cantidad}</TableCell>
                <TableCell className="text-right">{formatearDinero(item.precioUnitario)}</TableCell>
                <TableCell className="text-right">{formatearDinero(item.descuento)}</TableCell>
                <TableCell className="text-right">{formatearDinero(item.precioSinImpuesto)}</TableCell>
                <TableCell className="text-right">{item.tarifaIva}%</TableCell>
                <TableCell className="text-right">{formatearDinero(item.impuesto)}</TableCell>
                <TableCell className="uppercase">{item.codigoImpuesto ?? "—"}</TableCell>
                <TableCell className="min-w-48 text-xs uppercase">
                  {item.detallesAdicionales.length > 0
                    ? item.detallesAdicionales.map((detalleFila) => `${detalleFila.nombre}: ${detalleFila.valor}`).join(" · ")
                    : "—"}
                </TableCell>
                <TableCell>
                  <div className="flex flex-col items-start gap-1.5">
                    {homologado ? (
                      <span className="chip chip--success">
                        Homologado{nombreHomologado ? <span className="uppercase">{` · ${nombreHomologado}`}</span> : null}
                      </span>
                    ) : (
                      <span className="chip chip--warning">Pendiente</span>
                    )}
                    {editable && !homologado ? (
                      <AppButton size="sm" variant="outline" onClick={() => onHomologar(item)}>
                        Homologar
                      </AppButton>
                    ) : null}
                    {editable && homologado ? (
                      <AppButton
                        size="sm"
                        variant="ghost"
                        loading={deshacer.isPending && deshacer.variables?.itemId === item.id}
                        onClick={() => deshacer.mutate({ comprobanteId: detalle.id, itemId: item.id })}
                      >
                        Deshacer
                      </AppButton>
                    ) : null}
                  </div>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}

function Homologados({ detalle }: Readonly<{ detalle: ComprobanteDetalle }>) {
  const productos = detalle.items.filter((item) => item.productoId !== null);
  const servicios = detalle.items.filter((item) => item.servicioId !== null);

  return (
    <>
      <TablaHomologados
        titulo="Productos"
        filas={productos.map((item) => ({
          id: item.id,
          codigo: item.productoCodigo ?? item.codigoPrincipal ?? "—",
          nombre: item.productoNombre ?? "—",
          descripcionXml: item.descripcion,
          cantidad: item.cantidad,
          precioSinImpuesto: item.precioSinImpuesto,
        }))}
        vacio="Sin productos homologados"
        columnaNombre="PRODUCTO"
      />
      <TablaHomologados
        titulo="Servicios"
        filas={servicios.map((item) => ({
          id: item.id,
          codigo: item.servicioCodigo ?? item.codigoPrincipal ?? "—",
          nombre: item.servicioNombre ?? "—",
          descripcionXml: item.descripcion,
          cantidad: item.cantidad,
          precioSinImpuesto: item.precioSinImpuesto,
        }))}
        vacio="Sin servicios homologados"
        columnaNombre="SERVICIO"
      />
    </>
  );
}

interface FilaHomologada {
  id: number;
  codigo: string;
  nombre: string;
  descripcionXml: string;
  cantidad: number;
  precioSinImpuesto: number;
}

function TablaHomologados({
  titulo,
  filas,
  vacio,
  columnaNombre,
}: Readonly<{ titulo: string; filas: FilaHomologada[]; vacio: string; columnaNombre: string }>) {
  return (
    <section className="flex flex-col gap-2">
      <span className="text-sm font-semibold">{titulo}</span>
      {filas.length === 0 ? (
        <p className="text-xs text-muted-foreground">{vacio}</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>CÓDIGO</TableHead>
                <TableHead>{columnaNombre}</TableHead>
                <TableHead>DESCRIPCIÓN XML</TableHead>
                <TableHead className="text-right">CANTIDAD</TableHead>
                <TableHead className="text-right">PRECIO SIN IMPUESTO</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filas.map((fila) => (
                <TableRow key={fila.id}>
                  <TableCell className="uppercase">{fila.codigo}</TableCell>
                  <TableCell className="uppercase">{fila.nombre}</TableCell>
                  <TableCell className="uppercase">{fila.descripcionXml}</TableCell>
                  <TableCell className="text-right">{fila.cantidad}</TableCell>
                  <TableCell className="text-right">{formatearDinero(fila.precioSinImpuesto)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  );
}
