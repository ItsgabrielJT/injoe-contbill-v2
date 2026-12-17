"use client";

import dynamic from "next/dynamic";

const CuentasPorCobrarPage = dynamic(
  () =>
    import("@/modules/cuentas-por-cobrar/presentation/pages/cuentas-por-cobrar-page").then(
      (modulo) => modulo.CuentasPorCobrarPage,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">CARGANDO CUENTAS POR COBRAR…</div>
    ),
  },
);

export default function Page() {
  return <CuentasPorCobrarPage />;
}
