"use client";

import dynamic from "next/dynamic";

const CuentasPorPagarPage = dynamic(
  () =>
    import("@/modules/cuentas-por-pagar/presentation/pages/cuentas-por-pagar-page").then(
      (modulo) => modulo.CuentasPorPagarPage,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando cuentas por pagar…</div>
    ),
  },
);

export default function Page() {
  return <CuentasPorPagarPage />;
}
