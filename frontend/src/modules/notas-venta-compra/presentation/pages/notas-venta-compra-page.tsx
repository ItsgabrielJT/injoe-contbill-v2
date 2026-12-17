"use client";

import { PlusIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { NuevoPagoModal } from "@/modules/pagos/presentation/components/nuevo-pago-modal";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { AppModal } from "@/shared/components/app-modal";
import { PageHeader } from "@/shared/components/page-header";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import type { DetallesNotaInput, LineaIngresoNota, NotaInput, ProcesarNotaInput } from "../../domain/entities";
import { useNotaUrl } from "../hooks/use-nota-url";
import { mensajeErrorNota, useAccionesNota, useDetalleNota } from "../hooks/use-notas";
import { AuditoriaNotasSection } from "../sections/auditoria-notas-section";
import { NotasTableSection } from "../sections/notas-table-section";
import { IngresarStockModal } from "../components/ingresar-stock-modal";
import { NotaDetalleDrawer } from "../components/nota-detalle-drawer";
import { ProcesarNotaModal } from "../components/procesar-nota-modal";
import { NotaForm } from "../forms/nota-form";
import { EditarDetallesNotaModal } from "../components/editar-detalles-nota-modal";

const FORM_ID = "formulario-nota-venta-compra";

type ModoFormulario = "crear" | "editar" | null;

/** Página de NOTAS DE VENTA EN COMPRAS: listado, drawer de detalle (acciones dentro) y modal de borrador. */
export function NotasVentaCompraPage() {
  const [vista, setVista] = useState<"listado" | "auditoria">("listado");
  const { notaId, abrir, cerrar } = useNotaUrl();
  const detalle = useDetalleNota(notaId);

  const [modo, setModo] = useState<ModoFormulario>(null);
  const [idEditado, setIdEditado] = useState<number | null>(null);
  const detalleEditado = useDetalleNota(idEditado);
  const [procesarAbierto, setProcesarAbierto] = useState(false);
  const [ingresarAbierto, setIngresarAbierto] = useState(false);
  const [anularAbierto, setAnularAbierto] = useState(false);
  const [errorAnular, setErrorAnular] = useState<string | null>(null);
  const [eliminarFila, setEliminarFila] = useState<{ id: number; numeroNota: string } | null>(null);
  const [pagarAbierto, setPagarAbierto] = useState(false);
  const [detallesAbierto, setDetallesAbierto] = useState(false);
  const [errorDetalles, setErrorDetalles] = useState<string | null>(null);

  const acciones = useAccionesNota();
  const nota = detalle.data;

  const formularioListo = modo === "crear" || (modo === "editar" && detalleEditado.data !== undefined);
  const modalAbierto = modo !== null && formularioListo;

  function cerrarFormulario() {
    setModo(null);
    setIdEditado(null);
  }

  function editar(id: number) {
    setIdEditado(id);
    setModo("editar");
  }

  function manejarGuardar(input: NotaInput) {
    acciones.guardar.mutate(
      { id: modo === "editar" ? idEditado : null, input },
      {
        onSuccess: (guardada) => {
          toast.success(modo === "editar" ? "BORRADOR ACTUALIZADO" : "BORRADOR CREADO");
          cerrarFormulario();
          if (modo === "crear") abrir(guardada.id);
        },
        onError: (error) => toast.error(mensajeErrorNota(error)),
      },
    );
  }

  function confirmarProcesar(datos: ProcesarNotaInput) {
    if (!nota) return;
    acciones.procesar.mutate(
      { id: nota.id, datos },
      {
        onSuccess: () => {
          toast.success("NOTA PROCESADA");
          setProcesarAbierto(false);
        },
        onError: (error) => toast.error(mensajeErrorNota(error)),
      },
    );
  }

  function confirmarDetalles(datos: DetallesNotaInput) {
    if (!nota) return;
    setErrorDetalles(null);
    acciones.editarDetalles.mutate(
      { id: nota.id, datos },
      {
        onSuccess: () => {
          toast.success("DETALLES ACTUALIZADOS");
          setDetallesAbierto(false);
        },
        onError: (error) => setErrorDetalles(mensajeErrorNota(error)),
      },
    );
  }

  function confirmarIngresar(lineas: LineaIngresoNota[]) {
    if (!nota) return;
    acciones.ingresarStock.mutate(
      { id: nota.id, lineas },
      {
        onSuccess: () => {
          toast.success("PRODUCTOS INGRESADOS AL STOCK");
          setIngresarAbierto(false);
        },
        onError: (error) => toast.error(mensajeErrorNota(error)),
      },
    );
  }

  function confirmarAnular(motivo: string) {
    if (!nota) return;
    setErrorAnular(null);
    acciones.anular.mutate(
      { id: nota.id, motivo },
      {
        onSuccess: () => {
          toast.success("NOTA ANULADA");
          setAnularAbierto(false);
        },
        onError: (error) => setErrorAnular(mensajeErrorNota(error)),
      },
    );
  }

  function confirmarEliminar() {
    if (!eliminarFila) return;
    const id = eliminarFila.id;
    acciones.eliminar.mutate(id, {
      onSuccess: () => {
        toast.success("BORRADOR ELIMINADO");
        setEliminarFila(null);
        if (notaId === id) cerrar();
      },
      onError: (error) => {
        toast.error(mensajeErrorNota(error));
        setEliminarFila(null);
      },
    });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="NOTAS DE VENTA EN COMPRAS"
        description="BORRADORES, NOTAS PROCESADAS, INGRESO DE STOCK, PAGOS Y ANULACIONES."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">LISTADO</TabsTrigger>
          <TabsTrigger value="auditoria">AUDITORÍA</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <NotasTableSection
            onAbrir={(fila) => abrir(fila.id)}
            onEditar={(fila) => editar(fila.id)}
            onEliminar={(fila) => setEliminarFila({ id: fila.id, numeroNota: fila.numeroNota })}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setModo("crear")}>
                NUEVO BORRADOR
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaNotasSection />
        </TabsContent>
      </Tabs>

      <NotaDetalleDrawer
        abierto={notaId !== null}
        onCerrar={cerrar}
        cargando={detalle.isPending && notaId !== null}
        error={detalle.isError ? mensajeErrorNota(detalle.error) : null}
        detalle={nota}
        onEditar={() => {
          if (nota) {
            cerrar();
            editar(nota.id);
          }
        }}
        onProcesar={() => setProcesarAbierto(true)}
        onIngresarStock={() => setIngresarAbierto(true)}
        onAnular={() => setAnularAbierto(true)}
        onEliminar={() => {
          if (nota) setEliminarFila({ id: nota.id, numeroNota: nota.numeroNota });
        }}
        onPagar={() => setPagarAbierto(true)}
        onEditarDetalles={() => {
          setErrorDetalles(null);
          setDetallesAbierto(true);
        }}
      />

      <AppModal
        open={modalAbierto}
        onOpenChange={(siguiente) => {
          if (!siguiente) cerrarFormulario();
        }}
        title={modo === "editar" ? "EDITAR BORRADOR DE NOTA" : "NUEVO BORRADOR DE NOTA"}
        size="xl"
        footer={
          <>
            <AppButton variant="outline" onClick={cerrarFormulario} disabled={acciones.guardar.isPending}>
              CANCELAR
            </AppButton>
            <AppButton type="submit" form={FORM_ID} loading={acciones.guardar.isPending}>
              GUARDAR
            </AppButton>
          </>
        }
      >
        {modalAbierto ? (
          <NotaForm
            key={modo === "editar" ? `editar-${idEditado}` : "crear"}
            formId={FORM_ID}
            detalle={modo === "editar" ? (detalleEditado.data ?? null) : null}
            onSubmit={manejarGuardar}
          />
        ) : null}
      </AppModal>

      {nota ? (
        <>
          <ProcesarNotaModal
            abierto={procesarAbierto}
            onCerrar={() => setProcesarAbierto(false)}
            numeroNota={nota.numeroNota}
            guardando={acciones.procesar.isPending}
            onConfirmar={confirmarProcesar}
          />
          {ingresarAbierto ? (
            <IngresarStockModal
              abierto={ingresarAbierto}
              onCerrar={() => setIngresarAbierto(false)}
              detalle={nota}
              guardando={acciones.ingresarStock.isPending}
              onConfirmar={confirmarIngresar}
            />
          ) : null}
          {detallesAbierto ? (
            <EditarDetallesNotaModal
              abierto={detallesAbierto}
              onCerrar={() => setDetallesAbierto(false)}
              detalle={nota}
              guardando={acciones.editarDetalles.isPending}
              error={errorDetalles}
              onConfirmar={confirmarDetalles}
            />
          ) : null}
          <NuevoPagoModal
            abierto={pagarAbierto}
            onCerrar={() => setPagarAbierto(false)}
            proveedorInicial={{
              id: nota.proveedor.id,
              nombre: nota.proveedor.nombre,
              identificacion: nota.proveedor.identificacion,
            }}
            cuotasIniciales={nota.cuotas.filter((cuota) => cuota.saldo > 0 && cuota.estado !== "ANULADA").map((cuota) => cuota.id)}
          />
          <VoidReasonDialog
            open={anularAbierto}
            onOpenChange={setAnularAbierto}
            title="ANULAR NOTA"
            description={`SE ANULARÁ LA NOTA ${nota.numeroNota}. SE REVERTIRÁ EL INGRESO DE STOCK Y SE ANULARÁN LAS CUOTAS POR PAGAR.`}
            confirmLabel="ANULAR"
            warning="NO SE PUEDE ANULAR SI TIENE PAGOS VIGENTES O FALTA STOCK PARA EL REVERSO."
            reasonLabel="MOTIVO DE ANULACIÓN"
            idPrefix="anular-nota-venta-compra"
            loading={acciones.anular.isPending}
            error={errorAnular}
            onConfirm={confirmarAnular}
          />
        </>
      ) : null}

      <AppConfirmDialog
        open={eliminarFila !== null}
        onOpenChange={(siguiente) => {
          if (!siguiente) setEliminarFila(null);
        }}
        title="ELIMINAR BORRADOR"
        description={`¿SEGURO QUE DESEA ELIMINAR EL BORRADOR ${eliminarFila?.numeroNota ?? ""}? EL REGISTRO DEJARÁ DE LISTARSE.`}
        confirmLabel="ELIMINAR"
        tone="danger"
        loading={acciones.eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}
