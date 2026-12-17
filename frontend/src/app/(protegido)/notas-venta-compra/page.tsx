"use client";

import dynamic from "next/dynamic";

const NotasVentaCompraPage = dynamic(
  () => import("@/modules/notas-venta-compra").then((modulo) => modulo.NotasVentaCompraPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando notas de venta en compras…</div>
    ),
  },
);

export default function Page() {
  return <NotasVentaCompraPage />;
}
