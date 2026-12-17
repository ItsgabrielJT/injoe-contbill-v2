"use client";

import dynamic from "next/dynamic";

const NotasVentaCompraPage = dynamic(
  () => import("@/modules/notas-venta-compra").then((modulo) => modulo.NotasVentaCompraPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">CARGANDO NOTAS DE VENTA EN COMPRAS…</div>
    ),
  },
);

export default function Page() {
  return <NotasVentaCompraPage />;
}
