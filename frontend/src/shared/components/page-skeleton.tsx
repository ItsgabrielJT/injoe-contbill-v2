/** Esqueleton de carga para los guards de sesión; evita un spinner de página completa. */
export function PageSkeleton() {
  return (
    <div className="flex min-h-dvh" aria-busy="true" aria-label="Cargando">
      <div className="hidden w-64 shrink-0 flex-col gap-4 border-r border-border bg-card p-5 md:flex">
        <div className="h-10 w-10 animate-pulse rounded-lg bg-muted" />
        <div className="h-4 w-32 animate-pulse rounded bg-muted" />
        <div className="mt-6 h-8 w-full animate-pulse rounded-md bg-muted" />
      </div>
      <div className="flex flex-1 flex-col gap-6 p-8">
        <div className="h-8 w-64 animate-pulse rounded bg-muted" />
        <div className="h-40 w-full max-w-2xl animate-pulse rounded-xl bg-muted" />
      </div>
    </div>
  );
}
