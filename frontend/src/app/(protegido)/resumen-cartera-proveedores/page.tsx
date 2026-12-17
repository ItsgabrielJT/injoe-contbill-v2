"use client";

import dynamic from "next/dynamic";

const ResumenCarteraPage = dynamic(
  () =>
    import("@/modules/resumen-cartera/presentation/pages/resumen-cartera-page").then(
      (modulo) => modulo.ResumenCarteraPage,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">Cargando resumen cartera…</div>
    ),
  },
);

export default function Page() {
  return <ResumenCarteraPage tipo="proveedores" />;
}
