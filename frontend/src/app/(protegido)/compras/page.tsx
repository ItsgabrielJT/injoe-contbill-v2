"use client";

import dynamic from "next/dynamic";

const ComprasPage = dynamic(
  () => import("@/modules/compras/presentation/pages/compras-page").then((modulo) => modulo.ComprasPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando compras…</div>
    ),
  },
);

export default function Page() {
  return <ComprasPage />;
}
