"use client";

import dynamic from "next/dynamic";

const CobrosPage = dynamic(
  () => import("@/modules/cobros/presentation/pages/cobros-page").then((modulo) => modulo.CobrosPage),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando cobros…</div>
    ),
  },
);

export default function Page() {
  return <CobrosPage />;
}
