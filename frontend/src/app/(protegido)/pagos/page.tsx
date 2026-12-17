"use client";

import dynamic from "next/dynamic";

const PagosPage = dynamic(
  () => import("@/modules/pagos/presentation/pages/pagos-page").then((modulo) => modulo.PagosPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando pagos…</div>
    ),
  },
);

export default function Page() {
  return <PagosPage />;
}
