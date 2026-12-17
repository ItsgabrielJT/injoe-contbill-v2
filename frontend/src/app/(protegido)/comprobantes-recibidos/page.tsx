"use client";

import dynamic from "next/dynamic";

const ComprobantesRecibidosPage = dynamic(
  () =>
    import("@/modules/comprobantes-recibidos/presentation/pages/comprobantes-recibidos-page").then(
      (modulo) => modulo.ComprobantesRecibidosPage,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando comprobantes…</div>
    ),
  },
);

export default function Page() {
  return <ComprobantesRecibidosPage />;
}
