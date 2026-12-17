"use client";

import dynamic from "next/dynamic";

const NotasCreditoProveedorPage = dynamic(
  () => import("@/modules/notas-credito-proveedor").then((modulo) => modulo.NotasCreditoProveedorPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">CARGANDO NOTAS DE CRÉDITO…</div>
    ),
  },
);

export default function Page() {
  return <NotasCreditoProveedorPage />;
}
