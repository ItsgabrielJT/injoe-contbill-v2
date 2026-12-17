"use client";

import { useQuery } from "@tanstack/react-query";
import { PlusIcon, Trash2Icon } from "lucide-react";
import { AsyncSelect } from "@/shared/components/async-select";
import { AppButton } from "@/shared/components/app-button";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { SectionCard } from "@/shared/components/section-card";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextareaField } from "@/shared/components/textarea-field";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { Input } from "@/shared/components/ui/input";
import { formatearDinero, formatearFecha, formatearFechaHora } from "@/shared/lib/formato";
import type { ItemCatalogoCompra, TipoImpuesto, VistaPreviaImportacion } from "../../domain/entities";
import { COMPRAS_KEY } from "../../domain/query-keys";
import { TIPO_IMPUESTO_OPCIONES } from "../../domain/status";
import { comprasApi } from "../../infrastructure/compras-api";
import {
  calcularTotales,
  lineaManual,
  type BorradorImportacion,
  type LineaBorrador,
} from "./importacion-compra-borrador";

interface RevisarImportacionCompraProps {
  previa: VistaPreviaImportacion;
  borrador: BorradorImportacion;
  onCambiar: (siguiente: BorradorImportacion) => void;
}

const TOLERANCIA_DIFERENCIA = 0.005;

function opcionesSelect(lista: { id: number; nombre: string }[] | undefined) {
  return (lista ?? []).map((opcion) => ({ value: opcion.id, label: opcion.nombre }));
}

function claveHomologacion(linea: LineaBorrador): string | null {
  if (!linea.homologacion) return null;
  return `${linea.homologacion.tipo === "PRODUCTO" ? "P" : "S"}-${linea.homologacion.id}`;
}

function etiquetaOrigen(origen: LineaBorrador["origen"]): string | null {
  if (origen === "TABLA") return "Sugerencia: homologación guardada";
  if (origen === "CODIGO") return "Sugerencia: código del producto";
  return null;
}

/** Datos del comprobante, proveedor, opciones de compra, líneas con homologación y totales. */
export function RevisarImportacionCompra({ previa, borrador, onCambiar }: RevisarImportacionCompraProps) {
  const catalogoBodegas = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "bodegas"], queryFn: () => comprasApi.listarBodegas() });
  const catalogoTiposCredito = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "tipos-credito"], queryFn: () => comprasApi.listarTiposCredito() });
  const catalogoSustentos = useQuery({ queryKey: [COMPRAS_KEY, "catalogo", "sustentos"], queryFn: () => comprasApi.listarSustentos() });

  const proveedorId = previa.proveedor?.id ?? null;
  const totalesCalculados = calcularTotales(borrador.lineas);
  const totalesXml = previa.totales;

  function cambiarLinea(clave: string, cambios: Partial<LineaBorrador>) {
    onCambiar({
      ...borrador,
      lineas: borrador.lineas.map((linea) => (linea.clave === clave ? { ...linea, ...cambios } : linea)),
    });
  }

  function quitarLinea(clave: string) {
    onCambiar({ ...borrador, lineas: borrador.lineas.filter((linea) => linea.clave !== clave) });
  }

  function cambiarProveedorNuevo(campo: "identificacion" | "nombres" | "razonSocial" | "direccion" | "telefono" | "correo", valor: string) {
    if (!borrador.proveedorNuevo) return;
    onCambiar({ ...borrador, proveedorNuevo: { ...borrador.proveedorNuevo, [campo]: valor } });
  }

  const filasTotales: { concepto: string; xml: number; calculado: number }[] = [
    { concepto: "Subtotal 15%", xml: totalesXml.subtotal15, calculado: totalesCalculados.subtotal15 },
    { concepto: "IVA 15%", xml: totalesXml.iva15, calculado: totalesCalculados.iva15 },
    { concepto: "Subtotal 5%", xml: totalesXml.subtotal5, calculado: totalesCalculados.subtotal5 },
    { concepto: "IVA 5%", xml: totalesXml.iva5, calculado: totalesCalculados.iva5 },
    { concepto: "Subtotal 0%", xml: totalesXml.subtotal0, calculado: totalesCalculados.subtotal0 },
    { concepto: "No objeto de IVA", xml: totalesXml.subtotalObjeto, calculado: totalesCalculados.subtotalObjeto },
    { concepto: "Exento de IVA", xml: totalesXml.subtotalExento, calculado: totalesCalculados.subtotalExento },
    { concepto: "Descuento", xml: totalesXml.descuento, calculado: totalesCalculados.descuento },
    { concepto: "Total", xml: totalesXml.total, calculado: totalesCalculados.total },
  ];

  return (
    <div className="flex flex-col gap-4">
      {previa.advertencias.length > 0 ? (
        <Alert variant="destructive">
          <AlertDescription>
            <ul className="list-disc pl-4">
              {previa.advertencias.map((texto) => (
                <li key={texto}>{texto}</li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      ) : null}

      <SectionCard title="Datos del comprobante">
        <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <Dato etiqueta="Formato" valor={previa.formato} />
          <Dato etiqueta="Número" valor={previa.numeroDocumento} />
          <Dato etiqueta="Fecha de emisión" valor={formatearFecha(previa.fechaEmision)} />
          <Dato etiqueta="Número de autorización" valor={previa.numeroAutorizacion ?? "—"} />
          <Dato etiqueta="Fecha de autorización SRI" valor={formatearFechaHora(previa.fechaAutorizacionSri)} />
          <Dato etiqueta="Clave de acceso" valor={previa.claveAcceso ?? "—"} />
          <Dato etiqueta="Emisor" valor={`${previa.emisor.ruc} · ${previa.emisor.razonSocial}`} />
        </dl>
      </SectionCard>

      <SectionCard title="Proveedor">
        {previa.proveedor ? (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="font-semibold">{previa.proveedor.identificacion} · {previa.proveedor.nombres}</span>
            <span className="text-muted-foreground">{previa.proveedor.activo ? "Activo" : "Inactivo"}</span>
          </div>
        ) : borrador.proveedorNuevo ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <p className="col-span-full text-sm font-semibold">Proveedor nuevo: se creará al confirmar.</p>
            <FormField label="Identificación" htmlFor="importacion-prov-identificacion" required>
              <Input id="importacion-prov-identificacion" value={borrador.proveedorNuevo.identificacion}
                onChange={(e) => cambiarProveedorNuevo("identificacion", e.target.value.toUpperCase())} />
            </FormField>
            <FormField label="Nombres" htmlFor="importacion-prov-nombres" required>
              <Input id="importacion-prov-nombres" value={borrador.proveedorNuevo.nombres}
                onChange={(e) => cambiarProveedorNuevo("nombres", e.target.value.toUpperCase())} />
            </FormField>
            <FormField label="Razón social" htmlFor="importacion-prov-razon">
              <Input id="importacion-prov-razon" value={borrador.proveedorNuevo.razonSocial}
                onChange={(e) => cambiarProveedorNuevo("razonSocial", e.target.value.toUpperCase())} />
            </FormField>
            <FormField label="Dirección" htmlFor="importacion-prov-direccion">
              <Input id="importacion-prov-direccion" value={borrador.proveedorNuevo.direccion}
                onChange={(e) => cambiarProveedorNuevo("direccion", e.target.value.toUpperCase())} />
            </FormField>
            <FormField label="Teléfono" htmlFor="importacion-prov-telefono">
              <Input id="importacion-prov-telefono" value={borrador.proveedorNuevo.telefono}
                onChange={(e) => cambiarProveedorNuevo("telefono", e.target.value)} />
            </FormField>
            <FormField label="Correo" htmlFor="importacion-prov-correo">
              <Input id="importacion-prov-correo" value={borrador.proveedorNuevo.correo}
                onChange={(e) => cambiarProveedorNuevo("correo", e.target.value.toUpperCase())} />
            </FormField>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Sin proveedor.</p>
        )}
      </SectionCard>

      <SectionCard title="Datos de la compra">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <FormField label="Bodega" htmlFor="importacion-bodega">
            <SimpleSelect
              id="importacion-bodega"
              options={opcionesSelect(catalogoBodegas.data)}
              value={borrador.bodegaId}
              placeholder="Seleccione"
              clearable
              onChange={(valor) => onCambiar({ ...borrador, bodegaId: valor })}
            />
          </FormField>
          <FormField label="Tipo de crédito" htmlFor="importacion-credito">
            <SimpleSelect
              id="importacion-credito"
              options={opcionesSelect(catalogoTiposCredito.data)}
              value={borrador.tipoCreditoId}
              placeholder="Seleccione"
              clearable
              onChange={(valor) => onCambiar({ ...borrador, tipoCreditoId: valor })}
            />
          </FormField>
          <FormField label="Sustento tributario" htmlFor="importacion-sustento">
            <SimpleSelect
              id="importacion-sustento"
              options={opcionesSelect(catalogoSustentos.data)}
              value={borrador.sustentoTributarioId}
              placeholder="Seleccione"
              clearable
              onChange={(valor) => onCambiar({ ...borrador, sustentoTributarioId: valor })}
            />
          </FormField>
          <div className="sm:col-span-2 lg:col-span-3">
            <TextareaField
              id="importacion-notas"
              label="Notas"
              rows={2}
              value={borrador.notas}
              onChange={(e) => onCambiar({ ...borrador, notas: e.target.value })}
            />
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Líneas">
        {borrador.lineas.length === 0 ? (
          <p className="mb-3 text-sm text-muted-foreground">Sin líneas en el comprobante. agregue las líneas manualmente.</p>
        ) : null}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1100px] text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-2 py-2 font-semibold">CÓDIGO PROV.</th>
                <th className="px-2 py-2 font-semibold">DESCRIPCIÓN</th>
                <th className="px-2 py-2 font-semibold">CANT.</th>
                <th className="px-2 py-2 font-semibold">P. UNIT</th>
                <th className="px-2 py-2 font-semibold">DESC %</th>
                <th className="px-2 py-2 font-semibold">IMPUESTO</th>
                <th className="px-2 py-2 font-semibold">HOMOLOGAR CON</th>
                <th className="px-2 py-2 font-semibold">BODEGA</th>
                <th className="px-2 py-2 font-semibold">RECORDAR</th>
                <th className="px-2 py-2 font-semibold"><span className="sr-only">ACCIONES</span></th>
              </tr>
            </thead>
            <tbody>
              {borrador.lineas.map((linea, indice) => {
                const numero = indice + 1;
                const etiqueta = etiquetaOrigen(linea.origen);
                return (
                  <tr key={linea.clave} className="border-b border-border/60 align-top">
                    <td className="px-2 py-2">
                      <Input aria-label={`Línea ${numero} código`} className="h-9 w-28" value={linea.codigo}
                        onChange={(e) => cambiarLinea(linea.clave, { codigo: e.target.value.toUpperCase() })} />
                    </td>
                    <td className="px-2 py-2">
                      <Input aria-label={`Línea ${numero} descripción`} className="h-9 min-w-[200px]" value={linea.descripcion}
                        onChange={(e) => cambiarLinea(linea.clave, { descripcion: e.target.value.toUpperCase() })} />
                    </td>
                    <td className="px-2 py-2">
                      <MoneyInput className="h-9 w-24" value={linea.cantidad} decimales={6}
                        onChange={(valor) => cambiarLinea(linea.clave, { cantidad: valor })} />
                    </td>
                    <td className="px-2 py-2">
                      <MoneyInput className="h-9 w-28" value={linea.precioUnitario} decimales={6}
                        onChange={(valor) => cambiarLinea(linea.clave, { precioUnitario: valor })} />
                    </td>
                    <td className="px-2 py-2">
                      <MoneyInput className="h-9 w-20" value={linea.descuentoPorcentaje}
                        onChange={(valor) => cambiarLinea(linea.clave, { descuentoPorcentaje: valor })} />
                    </td>
                    <td className="px-2 py-2">
                      <SimpleSelect<TipoImpuesto>
                        id={`importacion-impuesto-${indice}`}
                        options={TIPO_IMPUESTO_OPCIONES.map((opcion) => ({ value: opcion.value, label: opcion.label }))}
                        value={linea.tipoImpuesto}
                        placeholder="Seleccione"
                        onChange={(valor) => cambiarLinea(linea.clave, { tipoImpuesto: valor })}
                      />
                    </td>
                    <td className="px-2 py-2 min-w-[240px]">
                      <AsyncSelect<ItemCatalogoCompra>
                        id={`importacion-homologar-${indice}`}
                        value={claveHomologacion(linea)}
                        selectedLabel={linea.homologacion?.nombre ?? null}
                        uppercase
                        fetcher={(search) => comprasApi.buscarItems(search, proveedorId)}
                        getValue={(catalogo) => `${catalogo.tipo === "PRODUCTO" ? "P" : "S"}-${catalogo.id}`}
                        getLabel={(catalogo) => `${catalogo.codigo ? `${catalogo.codigo} · ` : ""}${catalogo.nombre}`}
                        queryKey={[COMPRAS_KEY, "items-importacion", proveedorId]}
                        placeholder="Buscar (3+ caracteres)…"
                        clearable
                        onChange={(catalogo) =>
                          cambiarLinea(linea.clave, {
                            homologacion: catalogo ? { tipo: catalogo.tipo, id: catalogo.id, nombre: catalogo.nombre } : null,
                            origen: null,
                          })
                        }
                      />
                      {etiqueta && linea.homologacion ? (
                        <span className="mt-1 inline-block rounded-md bg-info-soft px-2 py-0.5 text-[11px] font-semibold text-info">{etiqueta}</span>
                      ) : null}
                    </td>
                    <td className="px-2 py-2">
                      <SimpleSelect
                        id={`importacion-linea-bodega-${indice}`}
                        options={opcionesSelect(catalogoBodegas.data)}
                        value={linea.bodegaId}
                        placeholder="Seleccione"
                        clearable
                        onChange={(valor) => cambiarLinea(linea.clave, { bodegaId: valor })}
                      />
                    </td>
                    <td className="px-2 py-2">
                      <label className="flex items-center gap-2 text-xs font-semibold">
                        <Checkbox
                          aria-label={`Línea ${numero} recordar homologación`}
                          checked={linea.recordar}
                          onCheckedChange={(marcado) => cambiarLinea(linea.clave, { recordar: marcado === true })}
                        />
                        Recordar
                      </label>
                    </td>
                    <td className="px-2 py-2">
                      <button
                        type="button"
                        aria-label={`Quitar línea ${numero}`}
                        className="inline-flex size-8 items-center justify-center rounded-md text-destructive hover:bg-muted"
                        onClick={() => quitarLinea(linea.clave)}
                      >
                        <Trash2Icon className="size-4" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="mt-3">
          <AppButton
            variant="outline"
            size="sm"
            leftIcon={<PlusIcon className="h-4 w-4" />}
            onClick={() => onCambiar({ ...borrador, lineas: [...borrador.lineas, lineaManual(`manual-${Date.now()}`)] })}
          >
            Agregar línea
          </AppButton>
        </div>
      </SectionCard>

      <SectionCard title="Totales: XML vs calculado">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-2 py-2 font-semibold">CONCEPTO</th>
                <th className="px-2 py-2 text-right font-semibold">XML</th>
                <th className="px-2 py-2 text-right font-semibold">CALCULADO</th>
                <th className="px-2 py-2 text-right font-semibold">DIFERENCIA</th>
              </tr>
            </thead>
            <tbody>
              {filasTotales.map((fila) => {
                const diferencia = Math.round((fila.calculado - fila.xml) * 100) / 100;
                const conDiferencia = Math.abs(diferencia) > TOLERANCIA_DIFERENCIA;
                return (
                  <tr key={fila.concepto} className="border-b border-border/60">
                    <td className="px-2 py-1.5">{fila.concepto}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatearDinero(fila.xml)}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatearDinero(fila.calculado)}</td>
                    <td className={`px-2 py-1.5 text-right tabular-nums ${conDiferencia ? "font-semibold text-destructive" : ""}`}>
                      {formatearDinero(diferencia)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}

function Dato({ etiqueta, valor }: { etiqueta: string; valor: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs font-semibold text-muted-foreground">{etiqueta}</dt>
      <dd className="break-all font-medium">{valor}</dd>
    </div>
  );
}
