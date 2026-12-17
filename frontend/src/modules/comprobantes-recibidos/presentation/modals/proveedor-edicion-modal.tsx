"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import type { ProveedorInput } from "@/modules/proveedores/domain/entities";
import { PROVEEDORES_KEY } from "@/modules/proveedores/domain/query-keys";
import { actualizarProveedor, listarProveedores } from "@/modules/proveedores/infrastructure/proveedores-api";
import { ProveedorFormModal, type ProveedorFormValues } from "@/modules/proveedores/presentation/modals/proveedor-form-modal";
import { AppButton } from "@/shared/components/app-button";
import { AppModal } from "@/shared/components/app-modal";
import { Alert, AlertDescription } from "@/shared/components/ui/alert";
import { aMayusculas } from "@/shared/lib/formato";
import { normalizeEcPhone } from "@/shared/lib/phone";
import { COMPROBANTES_KEY } from "../../domain/query-keys";
import { useGruposProveedorOpciones } from "../hooks/use-registro-proveedores";
import { mensajeError } from "../errors";

export interface ProveedorEdicionModalProps {
  /** Proveedor del punto que coincide con el RUC emisor. */
  proveedorId: number;
  identificacion: string;
  onClose: () => void;
}

/** Cuerpo de guardado del proveedor: mismo mapeo que la página de proveedores (texto en MAYÚSCULAS). */
function aCuerpoProveedor(values: ProveedorFormValues): ProveedorInput {
  return {
    identificacion: values.identificacion,
    nombres: aMayusculas(values.nombres.trim()) ?? "",
    tipo_persona: values.tipo_persona,
    razon_social: aMayusculas(values.razon_social.trim()) || null,
    direccion: aMayusculas(values.direccion.trim()) || null,
    telefono: values.telefono.trim() === "" ? null : normalizeEcPhone(values.telefono),
    correo: values.correo.trim() || null,
    provincia_codigo: values.provincia_codigo,
    canton_codigo: values.canton_codigo,
    parroquia_codigo: values.parroquia_codigo,
    tipos_retencion_ids: values.tipos_retencion_ids,
    notas: aMayusculas(values.notas.trim()) || null,
    activo: values.activo,
    grupo_proveedor_id: values.grupo_proveedor_id,
  };
}

/** Edición del proveedor registrado (chip azul y drawer). Reutiliza el formulario de proveedores de injoe. */
export function ProveedorEdicionModal({ proveedorId, identificacion, onClose }: Readonly<ProveedorEdicionModalProps>) {
  const { sesion } = useSesionContext();
  const token = sesion?.accessToken ?? "";
  const queryClient = useQueryClient();
  const grupos = useGruposProveedorOpciones();
  const [guardando, setGuardando] = useState(false);

  // El listado de proveedores no tiene consulta por id: se busca por identificación y se toma el id exacto.
  const proveedor = useQuery({
    queryKey: [COMPROBANTES_KEY, "proveedor-edicion", proveedorId],
    queryFn: async () => {
      const lista = await listarProveedores(token, { page: 1, size: 25, search: identificacion });
      const hallado = lista.data.find((fila) => fila.id === proveedorId);
      if (hallado === undefined) throw new Error("No se encontró el proveedor");
      return hallado;
    },
    enabled: token !== "",
  });

  async function guardar(values: ProveedorFormValues) {
    setGuardando(true);
    try {
      await actualizarProveedor(token, proveedorId, aCuerpoProveedor(values));
      toast.success("Proveedor actualizado");
      await Promise.all(
        [COMPROBANTES_KEY, PROVEEDORES_KEY].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
      );
      onClose();
    } catch (error) {
      toast.error(mensajeError(error));
    } finally {
      setGuardando(false);
    }
  }

  if (proveedor.isError) {
    return (
      <AppModal
        open
        onOpenChange={(abierto) => {
          if (!abierto) onClose();
        }}
        title="Editar proveedor"
        size="md"
        footer={
          <AppButton type="button" className="ml-auto" onClick={onClose}>
            Cerrar
          </AppButton>
        }
      >
        <Alert variant="destructive" role="alert">
          <AlertDescription>{mensajeError(proveedor.error)}</AlertDescription>
        </Alert>
      </AppModal>
    );
  }

  return (
    <ProveedorFormModal
      abierto={proveedor.data !== undefined}
      cargando={guardando}
      proveedor={proveedor.data ?? null}
      grupos={grupos.opciones}
      onClose={onClose}
      onSubmit={guardar}
    />
  );
}
