"use client";

import { useQuery } from "@tanstack/react-query";
import { PlusIcon, Trash2Icon } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { AsyncSelect } from "@/shared/components/async-select";
import { FormField } from "@/shared/components/form-field";
import { MoneyInput } from "@/shared/components/money-input";
import { SectionCard } from "@/shared/components/section-card";
import { SimpleSelect } from "@/shared/components/simple-select";
import { TextField } from "@/shared/components/text-field";
import { TextareaField } from "@/shared/components/textarea-field";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { Checkbox } from "@/shared/components/ui/checkbox";
import { formatearDinero, formatearFecha, formatearNumero } from "@/shared/lib/formato";
import type {
  ClienteOpcionCobro,
  CobroInput,
  CuotaPendienteCobro,
  FormaCobroInput,
} from "../../domain/entities";
import { COBROS_KEY } from "../../domain/query-keys";
import { repartirPorVencimiento, sumaSaldos, type AplicacionReparto } from "@/shared/domain/reparto";
import { estadoCuotaCobroInfo, requiereCuentaBancaria, requiereNumeroDocumento } from "../../domain/status";
import { cobrosApi } from "../../infrastructure/cobros-api";
import { mensajeErrorCobro, useAccionesCobro, useCuotasPendientes } from "../hooks/use-cobros";

const FORM_ID = "formulario-nuevo-cobro";
const PATRON_DECIMAL = /^\d+(\.\d{1,2})?$/;
const PATRON_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const MAX_DESCRIPCION = 500;
const MAX_NUMERO = 60;

/** Fila del formulario de formas de cobro. Monto como texto canónico. */
interface FilaForma {
  clave: number;
  formaPagoId: number | null;
  cuentaBancariaId: number | null;
  numeroDocumento: string;
  monto: string;
}

interface ErroresForma {
  forma?: string;
  cuenta?: string;
  numero?: string;
  monto?: string;
}

interface ErroresCobro {
  cliente?: string;
  fecha?: string;
  cuotas?: string;
  total?: string;
  formas?: string;
  filas: Record<number, ErroresForma>;
}

/** Fecha de hoy en YYYY-MM-DD (hora local). */
function fechaHoy(): string {
  const hoy = new Date();
  const mes = String(hoy.getMonth() + 1).padStart(2, "0");
  const dia = String(hoy.getDate()).padStart(2, "0");
  return `${hoy.getFullYear()}-${mes}-${dia}`;
}

/** Monto en centavos a partir de texto canónico. Vacío = 0. */
function centavos(texto: string): number {
  return texto === "" ? 0 : Math.round(Number(texto) * 100);
}

/** Texto canónico de dos decimales a partir de centavos. */
function desdeCentavos(valor: number): string {
  return (valor / 100).toFixed(2);
}

/** Código de forma de cobro de una fila, según el catálogo cargado. */
function codigoDeForma(formas: readonly { id: number; codigo: string }[], formaPagoId: number | null): string | undefined {
  return formas.find((forma) => forma.id === formaPagoId)?.codigo;
}

interface NuevoCobroModalProps {
  abierto: boolean;
  onCerrar: () => void;
  /** Cliente preseleccionado (desde CxC o factura). */
  clienteInicial?: ClienteOpcionCobro | null;
  /** Cuotas preseleccionadas (ids). Solo se marcan las que siguen pendientes con saldo. */
  cuotasIniciales?: readonly number[];
  /** Se llama tras guardar el cobro (p. ej. para recargar la factura abierta). */
  onCobrado?: () => void;
}

/** Modal NUEVO COBRO: elige cuotas de un cliente, reparte el total por vencimiento y registra las formas de cobro. */
export function NuevoCobroModal({ abierto, onCerrar, clienteInicial = null, cuotasIniciales = [], onCobrado }: Readonly<NuevoCobroModalProps>) {
  const acciones = useAccionesCobro();
  const [errorServidor, setErrorServidor] = useState<string | null>(null);

  function cerrar() {
    setErrorServidor(null);
    onCerrar();
  }

  function enviar(input: CobroInput) {
    setErrorServidor(null);
    acciones.crear.mutate(input, {
      onSuccess: (creado) => {
        toast.success(`COBRO ${String(creado.numero).padStart(9, "0")} PROCESADO`);
        onCobrado?.();
        cerrar();
      },
      onError: (error) => {
        const mensaje = mensajeErrorCobro(error);
        setErrorServidor(mensaje);
        toast.error(mensaje);
      },
    });
  }

  return (
    <AppModal
      open={abierto}
      onOpenChange={(siguiente) => {
        if (!siguiente) cerrar();
      }}
      title="NUEVO COBRO"
      description="COBRO A CLIENTE SOBRE CUOTAS PENDIENTES"
      size="xl"
      footer={
        <div className="flex w-full flex-col gap-2">
          {errorServidor ? (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{errorServidor}</AlertDescription>
            </Alert>
          ) : null}
          <div className="flex w-full items-center justify-end gap-2">
            <AppButton variant="outline" onClick={cerrar} disabled={acciones.crear.isPending}>
              CANCELAR
            </AppButton>
            <AppButton type="submit" form={FORM_ID} loading={acciones.crear.isPending}>
              GUARDAR COBRO
            </AppButton>
          </div>
        </div>
      }
    >
      {abierto ? (
        <NuevoCobroForm
          formId={FORM_ID}
          clienteInicial={clienteInicial}
          cuotasIniciales={cuotasIniciales}
          guardando={acciones.crear.isPending}
          onEnviar={enviar}
        />
      ) : null}
    </AppModal>
  );
}

interface NuevoCobroFormProps {
  formId: string;
  clienteInicial: ClienteOpcionCobro | null;
  cuotasIniciales: readonly number[];
  guardando: boolean;
  onEnviar: (input: CobroInput) => void;
}

function NuevoCobroForm({ formId, clienteInicial, cuotasIniciales, guardando, onEnviar }: Readonly<NuevoCobroFormProps>) {
  const hoy = fechaHoy();
  const siguienteClave = useRef(2);

  const [cliente, setCliente] = useState<ClienteOpcionCobro | null>(clienteInicial);
  const [fecha, setFecha] = useState(hoy);
  const [descripcion, setDescripcion] = useState("");
  const [seleccion, setSeleccion] = useState<number[]>([...cuotasIniciales]);
  /** null = total por defecto (suma de saldos seleccionados); texto = total editado a mano. */
  const [totalManual, setTotalManual] = useState<string | null>(null);
  const [formas, setFormas] = useState<FilaForma[]>([
    { clave: 1, formaPagoId: null, cuentaBancariaId: null, numeroDocumento: "", monto: "" },
  ]);
  const [errores, setErrores] = useState<ErroresCobro>({ filas: {} });

  const formasConsulta = useQuery({
    queryKey: [COBROS_KEY, "catalogo-formas"],
    queryFn: () => cobrosApi.listarFormasCobro(),
  });
  const cuentasConsulta = useQuery({
    queryKey: [COBROS_KEY, "catalogo-cuentas"],
    queryFn: () => cobrosApi.listarCuentasBancarias(),
  });
  const pendientes = useCuotasPendientes(cliente?.id ?? null);

  const cuotas: CuotaPendienteCobro[] = (pendientes.data ?? []).filter((cuota) => cuota.saldo > 0);
  const seleccionadas = cuotas.filter((cuota) => seleccion.includes(cuota.id));
  const sumaSeleccion = sumaSaldos(seleccionadas);
  const totalTexto = totalManual ?? desdeCentavos(Math.round(sumaSeleccion * 100));
  const reparto: AplicacionReparto[] = repartirPorVencimiento(seleccionadas, Number(totalTexto || 0));
  const sumaFormasCentavos = formas.reduce((suma, fila) => suma + centavos(fila.monto), 0);
  const diferenciaCentavos = centavos(totalTexto) - sumaFormasCentavos;
  const formasCatalogo = formasConsulta.data ?? [];
  const cuentasCatalogo = cuentasConsulta.data ?? [];

  function cambiarCliente(item: ClienteOpcionCobro | null) {
    setCliente(item);
    setSeleccion([]);
    setTotalManual(null);
  }

  function alternarCuota(cuota: CuotaPendienteCobro, marcada: boolean) {
    setSeleccion((actual) =>
      marcada ? [...actual.filter((id) => id !== cuota.id), cuota.id] : actual.filter((id) => id !== cuota.id),
    );
    setTotalManual(null);
  }

  function actualizarFila(clave: number, cambios: Partial<FilaForma>) {
    setFormas((actual) => actual.map((fila) => (fila.clave === clave ? { ...fila, ...cambios } : fila)));
  }

  function agregarFila() {
    const clave = siguienteClave.current;
    siguienteClave.current += 1;
    const pendiente = centavos(totalTexto) - sumaFormasCentavos;
    setFormas((actual) => [
      ...actual,
      {
        clave,
        formaPagoId: null,
        cuentaBancariaId: null,
        numeroDocumento: "",
        monto: pendiente > 0 ? desdeCentavos(pendiente) : "",
      },
    ]);
  }

  function quitarFila(clave: number) {
    setFormas((actual) => actual.filter((fila) => fila.clave !== clave));
  }

  function validar(): { errores: ErroresCobro; entrada: CobroInput | null } {
    const nuevos: ErroresCobro = { filas: {} };
    if (cliente === null) nuevos.cliente = "SELECCIONE UN CLIENTE";
    if (!PATRON_FECHA.test(fecha)) nuevos.fecha = "LA FECHA DEL COBRO ES OBLIGATORIA";
    else if (fecha > hoy) nuevos.fecha = "LA FECHA NO PUEDE SER FUTURA";
    if (seleccionadas.length === 0) nuevos.cuotas = "SELECCIONE AL MENOS UNA CUOTA";

    const totalCentavos = centavos(totalTexto);
    if (totalTexto === "" || !PATRON_DECIMAL.test(totalTexto) || totalCentavos <= 0) {
      nuevos.total = "EL TOTAL DEBE SER MAYOR A CERO";
    } else if (totalCentavos > Math.round(sumaSeleccion * 100)) {
      nuevos.total = "EL TOTAL NO PUEDE SUPERAR EL SALDO SELECCIONADO";
    }

    if (formas.length === 0) nuevos.formas = "AGREGUE AL MENOS UNA FORMA DE COBRO";
    for (const fila of formas) {
      const erroresFila: ErroresForma = {};
      const codigo = codigoDeForma(formasCatalogo, fila.formaPagoId);
      if (fila.formaPagoId === null) erroresFila.forma = "SELECCIONE LA FORMA DE COBRO";
      if (requiereCuentaBancaria(codigo) && fila.cuentaBancariaId === null) {
        erroresFila.cuenta = "ESTA FORMA EXIGE CUENTA BANCARIA";
      }
      if (fila.formaPagoId !== null && requiereNumeroDocumento(codigo)) {
        if (fila.numeroDocumento.trim() === "") erroresFila.numero = "EL NÚMERO DE DOCUMENTO ES OBLIGATORIO";
        else if (fila.numeroDocumento.trim().length > MAX_NUMERO) erroresFila.numero = `MÁXIMO ${MAX_NUMERO} CARACTERES`;
      }
      if (fila.monto === "" || !PATRON_DECIMAL.test(fila.monto) || centavos(fila.monto) <= 0) {
        erroresFila.monto = "EL MONTO DEBE SER MAYOR A CERO";
      }
      if (Object.keys(erroresFila).length > 0) nuevos.filas[fila.clave] = erroresFila;
    }
    if (!nuevos.total && formas.length > 0 && sumaFormasCentavos !== totalCentavos) {
      nuevos.formas = "LAS FORMAS DE COBRO DEBEN SUMAR EL TOTAL DEL COBRO";
    }

    const hayErrores =
      Boolean(nuevos.cliente || nuevos.fecha || nuevos.cuotas || nuevos.total || nuevos.formas) ||
      Object.keys(nuevos.filas).length > 0;
    if (hayErrores || cliente === null) return { errores: nuevos, entrada: null };

    const entrada: CobroInput = {
      clienteId: cliente.id,
      fecha,
      descripcion: descripcion.trim() === "" ? null : descripcion.trim(),
      cuotasIds: reparto.map((aplicacion) => aplicacion.cuotaId),
      total: totalTexto,
      formas: formas.map(
        (fila): FormaCobroInput => {
          const codigo = codigoDeForma(formasCatalogo, fila.formaPagoId);
          return {
            formaPagoId: fila.formaPagoId ?? 0,
            monto: fila.monto,
            cuentaBancariaId: requiereCuentaBancaria(codigo) ? fila.cuentaBancariaId : null,
            numeroDocumento: requiereNumeroDocumento(codigo) ? fila.numeroDocumento.trim() : null,
          };
        },
      ),
    };
    return { errores: nuevos, entrada };
  }

  function manejarEnvio(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const { errores: nuevos, entrada } = validar();
    setErrores(nuevos);
    if (entrada) onEnviar(entrada);
  }

  const cuotasMarcadas = new Set(seleccion);

  return (
    <form id={formId} noValidate className="flex flex-col gap-4 uppercase" onSubmit={manejarEnvio}>
      <SectionCard dense title="CLIENTE Y FECHA">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <FormField label="CLIENTE" htmlFor="cobro-cliente" required error={errores.cliente}>
            <AsyncSelect<ClienteOpcionCobro>
              id="cobro-cliente"
              value={cliente?.id ?? null}
              selectedLabel={cliente ? `${cliente.identificacion} · ${cliente.nombre}` : null}
              onChange={cambiarCliente}
              fetcher={(busqueda) => cobrosApi.buscarClientes(busqueda)}
              getValue={(item) => item.id}
              getLabel={(item) => `${item.identificacion} · ${item.nombre}`}
              queryKey={[COBROS_KEY, "clientes-nuevo-cobro"]}
              placeholder="BUSCAR CLIENTE (3+ CARACTERES)…"
              ariaInvalid={Boolean(errores.cliente)}
              uppercase
              clearable
            />
          </FormField>
          <FormField label="FECHA DEL COBRO" htmlFor="cobro-fecha" required error={errores.fecha}>
            <input
              id="cobro-fecha"
              type="date"
              max={hoy}
              value={fecha}
              onChange={(evento) => setFecha(evento.target.value)}
              aria-invalid={errores.fecha ? true : undefined}
              className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            />
          </FormField>
          <TextareaField
            id="cobro-descripcion"
            label="DESCRIPCIÓN"
            uppercase
            maxLength={MAX_DESCRIPCION}
            value={descripcion}
            onChange={(evento) => setDescripcion(evento.target.value)}
          />
        </div>
      </SectionCard>

      <SectionCard dense title="CUOTAS PENDIENTES">
        {cliente === null ? (
          <p className="text-sm text-muted-foreground">SELECCIONE UN CLIENTE PARA VER SUS CUOTAS.</p>
        ) : pendientes.isPending ? (
          <p className="text-sm text-muted-foreground">CARGANDO CUOTAS…</p>
        ) : pendientes.isError ? (
          <p className="text-sm text-destructive">{mensajeErrorCobro(pendientes.error)}</p>
        ) : cuotas.length === 0 ? (
          <p className="text-sm text-muted-foreground">EL CLIENTE NO TIENE CUOTAS PENDIENTES.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="w-10 px-2 py-2 font-semibold"><span className="sr-only">SELECCIONAR</span></th>
                  <th className="px-2 py-2 font-semibold">DOCUMENTO</th>
                  <th className="px-2 py-2 font-semibold"># CUOTA</th>
                  <th className="px-2 py-2 font-semibold">VENCE</th>
                  <th className="px-2 py-2 text-right font-semibold">$ CUOTA</th>
                  <th className="px-2 py-2 text-right font-semibold">$ RETENCIÓN</th>
                  <th className="px-2 py-2 text-right font-semibold">$ PAGADO</th>
                  <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                  <th className="px-2 py-2 font-semibold">ESTADO</th>
                </tr>
              </thead>
              <tbody>
                {cuotas.map((cuota) => {
                  const marcada = cuotasMarcadas.has(cuota.id);
                  const estado = estadoCuotaCobroInfo(cuota.estado);
                  return (
                    <tr key={cuota.id} className="border-b border-border/60">
                      <td className="px-2 py-2">
                        <Checkbox
                          aria-label={`SELECCIONAR CUOTA ${cuota.numeroCuota} DE ${cuota.numeroDocumento ?? ""}`}
                          checked={marcada}
                          onCheckedChange={(valor: boolean) => alternarCuota(cuota, valor)}
                        />
                      </td>
                      <td className="px-2 py-2 whitespace-nowrap">{`${cuota.tipoDocumento} ${cuota.numeroDocumento ?? "—"}`}</td>
                      <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                      <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.monto)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.retencion)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.pagado)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                      <td className="px-2 py-2 whitespace-nowrap">{estado.label}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {errores.cuotas ? <p className="mt-2 text-sm text-destructive">{errores.cuotas}</p> : null}
      </SectionCard>

      <SectionCard dense title="TOTAL DEL COBRO">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <FormField
            label="TOTAL DEL COBRO"
            htmlFor="cobro-total"
            required
            error={errores.total}
            hint={`POR DEFECTO: SUMA DE SALDOS SELECCIONADOS (${formatearDinero(sumaSeleccion)}). PUEDE SER UN ABONO PARCIAL.`}
          >
            <MoneyInput
              id="cobro-total"
              value={totalTexto}
              onChange={(valor) => setTotalManual(valor)}
              ariaInvalid={Boolean(errores.total)}
            />
          </FormField>
        </div>
        {reparto.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <p className="mb-2 text-sm font-semibold">REPARTO POR VENCIMIENTO</p>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left">
                  <th className="px-2 py-2 font-semibold">DOCUMENTO</th>
                  <th className="px-2 py-2 font-semibold"># CUOTA</th>
                  <th className="px-2 py-2 font-semibold">VENCE</th>
                  <th className="px-2 py-2 text-right font-semibold">$ SALDO</th>
                  <th className="px-2 py-2 text-right font-semibold">$ APLICA</th>
                </tr>
              </thead>
              <tbody>
                {reparto.map((aplicacion) => {
                  const cuota = seleccionadas.find((item) => item.id === aplicacion.cuotaId);
                  if (!cuota) return null;
                  return (
                    <tr key={cuota.id} className="border-b border-border/60">
                      <td className="px-2 py-2 whitespace-nowrap">{`${cuota.tipoDocumento} ${cuota.numeroDocumento ?? "—"}`}</td>
                      <td className="px-2 py-2 tabular-nums">{cuota.numeroCuota}</td>
                      <td className="px-2 py-2 whitespace-nowrap">{formatearFecha(cuota.fechaVencimiento)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(cuota.saldo)}</td>
                      <td className="px-2 py-2 text-right tabular-nums">{formatearDinero(aplicacion.monto)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </SectionCard>

      <SectionCard dense title="FORMAS DE COBRO">
        <div className="flex flex-col gap-3">
          {formas.map((fila) => {
            const codigo = codigoDeForma(formasCatalogo, fila.formaPagoId);
            const pideCuenta = requiereCuentaBancaria(codigo);
            const pideNumero = fila.formaPagoId !== null && requiereNumeroDocumento(codigo);
            const erroresFila = errores.filas[fila.clave] ?? {};
            return (
              <div key={fila.clave} className="grid gap-3 rounded-md border border-border p-3 sm:grid-cols-2 lg:grid-cols-[2fr_2fr_1.5fr_1fr_auto] lg:items-end">
                <FormField label="FORMA DE COBRO" htmlFor={`cobro-forma-${fila.clave}`} required error={erroresFila.forma}>
                  <SimpleSelect
                    id={`cobro-forma-${fila.clave}`}
                    options={formasCatalogo.map((forma) => ({ value: forma.id, label: forma.nombre }))}
                    value={fila.formaPagoId}
                    placeholder="SELECCIONE"
                    ariaInvalid={Boolean(erroresFila.forma)}
                    onChange={(valor) => actualizarFila(fila.clave, { formaPagoId: valor, cuentaBancariaId: null, numeroDocumento: "" })}
                  />
                </FormField>
                {pideCuenta ? (
                  <FormField label="CUENTA BANCARIA" htmlFor={`cobro-cuenta-${fila.clave}`} required error={erroresFila.cuenta}>
                    <SimpleSelect
                      id={`cobro-cuenta-${fila.clave}`}
                      options={cuentasCatalogo.map((cuenta) => ({
                        value: cuenta.id,
                        label: `${cuenta.banco ?? "SIN BANCO"} · ${cuenta.numero}`,
                      }))}
                      value={fila.cuentaBancariaId}
                      placeholder="SELECCIONE"
                      ariaInvalid={Boolean(erroresFila.cuenta)}
                      onChange={(valor) => actualizarFila(fila.clave, { cuentaBancariaId: valor })}
                    />
                  </FormField>
                ) : (
                  <div />
                )}
                {pideNumero ? (
                  <TextField
                    id={`cobro-numero-${fila.clave}`}
                    label="NÚMERO DE DOCUMENTO"
                    required
                    uppercase
                    maxLength={MAX_NUMERO}
                    value={fila.numeroDocumento}
                    error={erroresFila.numero}
                    onChange={(evento) => actualizarFila(fila.clave, { numeroDocumento: evento.target.value })}
                  />
                ) : (
                  <div />
                )}
                <FormField label="MONTO" htmlFor={`cobro-monto-${fila.clave}`} required error={erroresFila.monto}>
                  <MoneyInput
                    id={`cobro-monto-${fila.clave}`}
                    value={fila.monto}
                    onChange={(valor) => actualizarFila(fila.clave, { monto: valor })}
                    ariaInvalid={Boolean(erroresFila.monto)}
                  />
                </FormField>
                <AppButton
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label="QUITAR FORMA DE COBRO"
                  disabled={formas.length === 1}
                  onClick={() => quitarFila(fila.clave)}
                >
                  <Trash2Icon className="h-4 w-4" />
                </AppButton>
              </div>
            );
          })}
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <AppButton type="button" variant="outline" size="sm" leftIcon={<PlusIcon className="h-4 w-4" />} onClick={agregarFila}>
            AGREGAR FORMA DE COBRO
          </AppButton>
          <dl className="flex flex-wrap gap-4 text-sm">
            <div>
              <dt className="text-xs text-muted-foreground">TOTAL DEL COBRO</dt>
              <dd className="font-semibold tabular-nums">{formatearDinero(centavos(totalTexto) / 100)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">SUMA DE FORMAS</dt>
              <dd className="font-semibold tabular-nums">{formatearDinero(sumaFormasCentavos / 100)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">DIFERENCIA</dt>
              <dd className={`font-semibold tabular-nums ${diferenciaCentavos === 0 ? "" : "text-destructive"}`}>
                {formatearNumero(diferenciaCentavos / 100)}
              </dd>
            </div>
          </dl>
        </div>
        {errores.formas ? <p className="mt-2 text-sm text-destructive">{errores.formas}</p> : null}
      </SectionCard>

      {guardando ? <p className="text-sm text-muted-foreground">GUARDANDO COBRO…</p> : null}
    </form>
  );
}
