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
          toast.success(modo === "editar" ? "Borrador actualizado" : "Borrador creado");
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
          toast.success("Nota procesada");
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
          toast.success("Detalles actualizados");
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
          toast.success("Productos ingresados al stock");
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
          toast.success("Nota anulada");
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
        toast.success("Borrador eliminado");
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
        title="Notas de venta en compras"
        description="Borradores, notas procesadas, ingreso de stock, pagos y anulaciones."
      />
      <Tabs value={vista} onValueChange={(valor) => setVista(valor === "auditoria" ? "auditoria" : "listado")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="listado">Listado</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <NotasTableSection
            onAbrir={(fila) => abrir(fila.id)}
            onEditar={(fila) => editar(fila.id)}
            onEliminar={(fila) => setEliminarFila({ id: fila.id, numeroNota: fila.numeroNota })}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setModo("crear")}>
                Nuevo borrador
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
        title={modo === "editar" ? "Editar borrador de nota" : "Nuevo borrador de nota"}
        size="xl"
        footer={
          <>
            <AppButton variant="outline" onClick={cerrarFormulario} disabled={acciones.guardar.isPending}>
              Cancelar
            </AppButton>
            <AppButton type="submit" form={FORM_ID} loading={acciones.guardar.isPending}>
              Guardar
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
            title="Anular nota"
            description={`Se anulará la nota ${nota.numeroNota}. Se revertirá el ingreso de stock y se anularán las cuotas por pagar.`}
            confirmLabel="Anular"
            warning="No se puede anular si tiene pagos vigentes o falta stock para el reverso."
            reasonLabel="Motivo de anulación"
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
        title="Eliminar borrador"
        description={`¿seguro que desea eliminar el borrador ${eliminarFila?.numeroNota ?? ""}? El registro dejará de listarse.`}
        confirmLabel="Eliminar"
        tone="danger"
        loading={acciones.eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}
