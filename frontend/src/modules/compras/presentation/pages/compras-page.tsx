"use client";

import { PlusIcon, UploadIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AppButton } from "@/shared/components/app-button";
import { AppConfirmDialog } from "@/shared/components/app-confirm-dialog";
import { AppModal } from "@/shared/components/app-modal";
import { PageHeader } from "@/shared/components/page-header";
import { VoidReasonDialog } from "@/shared/components/void-reason-dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import type { CompraInput, DetallesCompraInput, DetalleCompra, LineaIngresoCompra, ProcesarCompraInput } from "../../domain/entities";
import { useCompraUrl } from "../hooks/use-compra-url";
import { mensajeErrorCompra, useAccionesCompra, useDetalleCompra } from "../hooks/use-compras";
import { AuditoriaComprasSection } from "../sections/auditoria-compras-section";
import { ComprasTableSection } from "../sections/compras-table-section";
import { CompraDetalleDrawer } from "../components/compra-detalle-drawer";
import { ImportarCompraModal } from "../components/importar-compra-modal";
import { HomologacionesSection } from "../sections/homologaciones-section";
import { IngresarStockModal } from "../components/ingresar-stock-modal";
import { ProcesarCompraModal } from "../components/procesar-compra-modal";
import { CompraForm } from "../forms/compra-form";
import { EditarDetallesModal } from "../components/editar-detalles-modal";
import { NuevoPagoModal } from "@/modules/pagos/presentation/components/nuevo-pago-modal";
import { NuevaNotaCreditoModal, type CompraOpcionNc } from "@/modules/notas-credito-proveedor";

const FORM_ID = "formulario-compra";

/** Datos de la compra que el modal de nota de crédito necesita para preseleccionarla. */
function compraParaNotaCredito(compra: DetalleCompra): CompraOpcionNc {
  return {
    id: compra.id,
    numero: compra.numeroDocumento,
    fecha: compra.fechaEmision,
    proveedorId: compra.proveedor.id,
    proveedorNombre: compra.proveedor.nombre,
    proveedorIdentificacion: compra.proveedor.identificacion,
    total: compra.totales.total,
  };
}

type ModoFormulario = "crear" | "editar" | null;

/** Página de COMPRAS: listado con filtros, drawer de detalle (acciones dentro) y modal de borrador. */
export function ComprasPage() {
  const [vista, setVista] = useState<"listado" | "auditoria" | "homologaciones">("listado");
  const [importarAbierto, setImportarAbierto] = useState(false);
  const { compraId, abrir, cerrar } = useCompraUrl();
  const detalle = useDetalleCompra(compraId);

  const [modo, setModo] = useState<ModoFormulario>(null);
  const [idEditado, setIdEditado] = useState<number | null>(null);
  const detalleEditado = useDetalleCompra(idEditado);
  const [procesarAbierto, setProcesarAbierto] = useState(false);
  const [ingresarAbierto, setIngresarAbierto] = useState(false);
  const [anularAbierto, setAnularAbierto] = useState(false);
  const [errorAnular, setErrorAnular] = useState<string | null>(null);
  const [eliminarFila, setEliminarFila] = useState<{ id: number; numeroDocumento: string } | null>(null);
  const [detallesAbierto, setDetallesAbierto] = useState(false);
  const [pagarAbierto, setPagarAbierto] = useState(false);
  const [notaCreditoAbierta, setNotaCreditoAbierta] = useState(false);
  const [errorDetalles, setErrorDetalles] = useState<string | null>(null);

  const acciones = useAccionesCompra();
  const compra = detalle.data;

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

  function manejarGuardar(input: CompraInput) {
    acciones.guardar.mutate(
      { id: modo === "editar" ? idEditado : null, input },
      {
        onSuccess: (guardada) => {
          toast.success(modo === "editar" ? "Borrador actualizado" : "Borrador creado");
          cerrarFormulario();
          if (modo === "crear") abrir(guardada.id);
        },
        onError: (error) => toast.error(mensajeErrorCompra(error)),
      },
    );
  }

  function confirmarProcesar(datos: ProcesarCompraInput) {
    if (!compra) return;
    acciones.procesar.mutate(
      { id: compra.id, datos },
      {
        onSuccess: () => {
          toast.success("Compra procesada");
          setProcesarAbierto(false);
        },
        onError: (error) => toast.error(mensajeErrorCompra(error)),
      },
    );
  }

  function confirmarIngresar(lineas: LineaIngresoCompra[]) {
    if (!compra) return;
    acciones.ingresarStock.mutate(
      { id: compra.id, lineas },
      {
        onSuccess: () => {
          toast.success("Productos ingresados al stock");
          setIngresarAbierto(false);
        },
        onError: (error) => toast.error(mensajeErrorCompra(error)),
      },
    );
  }

  function confirmarDetalles(datos: DetallesCompraInput) {
    if (!compra) return;
    setErrorDetalles(null);
    acciones.editarDetalles.mutate(
      { id: compra.id, datos },
      {
        onSuccess: () => {
          toast.success("Detalles actualizados");
          setDetallesAbierto(false);
        },
        onError: (error) => setErrorDetalles(mensajeErrorCompra(error)),
      },
    );
  }

  function confirmarAnular(motivo: string) {
    if (!compra) return;
    setErrorAnular(null);
    acciones.anular.mutate(
      { id: compra.id, motivo },
      {
        onSuccess: () => {
          toast.success("Compra anulada");
          setAnularAbierto(false);
        },
        onError: (error) => setErrorAnular(mensajeErrorCompra(error)),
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
        if (compraId === id) cerrar();
      },
      onError: (error) => {
        toast.error(mensajeErrorCompra(error));
        setEliminarFila(null);
      },
    });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        title="Compras"
        description="Borradores, compras procesadas, retenciones, ingreso de stock y anulaciones."
        actions={
          <AppButton variant="outline" leftIcon={<UploadIcon className="h-4 w-4" />} onClick={() => setImportarAbierto(true)}>
            Importar xml/ride
          </AppButton>
        }
      />
      <Tabs
        value={vista}
        onValueChange={(valor) => setVista(valor === "auditoria" || valor === "homologaciones" ? valor : "listado")}
        className="flex min-h-0 flex-1 flex-col gap-4"
      >
        <TabsList>
          <TabsTrigger value="listado">Listado</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoría</TabsTrigger>
          <TabsTrigger value="homologaciones">Homologaciones</TabsTrigger>
        </TabsList>
        <TabsContent value="listado" className="flex min-h-0 flex-1 flex-col pt-4">
          <ComprasTableSection
            onAbrir={(fila) => abrir(fila.id)}
            onEditar={(fila) => editar(fila.id)}
            onEliminar={(fila) => setEliminarFila({ id: fila.id, numeroDocumento: fila.numeroDocumento })}
            toolbarActions={
              <AppButton leftIcon={<PlusIcon className="h-4 w-4" />} onClick={() => setModo("crear")}>
                Nuevo borrador
              </AppButton>
            }
          />
        </TabsContent>
        <TabsContent value="auditoria" className="flex min-h-0 flex-1 flex-col pt-4">
          <AuditoriaComprasSection />
        </TabsContent>
        <TabsContent value="homologaciones" className="flex min-h-0 flex-1 flex-col pt-4">
          <HomologacionesSection />
        </TabsContent>
      </Tabs>

      {importarAbierto ? (
        <ImportarCompraModal
          onCerrar={() => setImportarAbierto(false)}
          onImportada={(nueva) => {
            toast.success("Compra importada");
            setImportarAbierto(false);
            abrir(nueva.id);
          }}
        />
      ) : null}

      <CompraDetalleDrawer
        abierto={compraId !== null}
        onCerrar={cerrar}
        cargando={detalle.isPending && compraId !== null}
        error={detalle.isError ? mensajeErrorCompra(detalle.error) : null}
        detalle={compra}
        onEditar={() => {
          if (compra) {
            cerrar();
            editar(compra.id);
          }
        }}
        onProcesar={() => setProcesarAbierto(true)}
        onIngresarStock={() => setIngresarAbierto(true)}
        onAnular={() => setAnularAbierto(true)}
        onEliminar={() => {
          if (compra) setEliminarFila({ id: compra.id, numeroDocumento: compra.numeroDocumento });
        }}
        onEditarDetalles={() => {
          setErrorDetalles(null);
          setDetallesAbierto(true);
        }}
        onPagar={() => setPagarAbierto(true)}
        onNotaCredito={() => setNotaCreditoAbierta(true)}
      />

      <AppModal
        open={modalAbierto}
        onOpenChange={(siguiente) => {
          if (!siguiente) cerrarFormulario();
        }}
        title={modo === "editar" ? "Editar borrador de compra" : "Nuevo borrador de compra"}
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
          <CompraForm
            key={modo === "editar" ? `editar-${idEditado}` : "crear"}
            formId={FORM_ID}
            detalle={modo === "editar" ? (detalleEditado.data ?? null) : null}
            onSubmit={manejarGuardar}
          />
        ) : null}
      </AppModal>

      {compra ? (
        <>
          <ProcesarCompraModal
            abierto={procesarAbierto}
            onCerrar={() => setProcesarAbierto(false)}
            numeroDocumento={compra.numeroDocumento}
            guardando={acciones.procesar.isPending}
            onConfirmar={confirmarProcesar}
          />
          {ingresarAbierto ? (
            <IngresarStockModal
              abierto={ingresarAbierto}
              onCerrar={() => setIngresarAbierto(false)}
              detalle={compra}
              guardando={acciones.ingresarStock.isPending}
              onConfirmar={confirmarIngresar}
            />
          ) : null}
          {detallesAbierto ? (
            <EditarDetallesModal
              abierto={detallesAbierto}
              onCerrar={() => setDetallesAbierto(false)}
              detalle={compra}
              guardando={acciones.editarDetalles.isPending}
              error={errorDetalles}
              onConfirmar={confirmarDetalles}
            />
          ) : null}
          <NuevoPagoModal
            abierto={pagarAbierto}
            onCerrar={() => setPagarAbierto(false)}
            proveedorInicial={{
              id: compra.proveedor.id,
              nombre: compra.proveedor.nombre,
              identificacion: compra.proveedor.identificacion,
            }}
            cuotasIniciales={compra.cuotas.filter((cuota) => cuota.saldo > 0 && cuota.estado !== "ANULADA").map((cuota) => cuota.id)}
          />
          {notaCreditoAbierta ? (
            <NuevaNotaCreditoModal
              abierto={notaCreditoAbierta}
              onCerrar={() => setNotaCreditoAbierta(false)}
              compraInicial={compraParaNotaCredito(compra)}
            />
          ) : null}
          <VoidReasonDialog
            open={anularAbierto}
            onOpenChange={setAnularAbierto}
            title="Anular compra"
            description={`Se anulará la compra ${compra.numeroDocumento}. Se revertirá el ingreso de stock y se anularán las cuotas por pagar.`}
            confirmLabel="Anular"
            warning="No se puede anular si tiene pagos o notas de crédito vigentes."
            reasonLabel="Motivo de anulación"
            idPrefix="anular-compra"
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
        description={`¿Seguro que desea eliminar el borrador ${eliminarFila?.numeroDocumento ?? ""}? El registro dejará de listarse.`}
        confirmLabel="Eliminar"
        tone="danger"
        loading={acciones.eliminar.isPending}
        onConfirm={confirmarEliminar}
      />
    </div>
  );
}

