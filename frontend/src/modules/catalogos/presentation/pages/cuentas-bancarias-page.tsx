"use client";

import { Suspense, useState } from "react";
import { PageHeader } from "@/shared/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/components/ui/tabs";
import { formatearDinero } from "@/shared/lib/formato";
import type { Banco, BancoInput, CuentaBancaria, CuentaBancariaInput } from "@/modules/catalogos/domain/entities";
import { bancosApi, cuentasBancariasApi } from "@/modules/catalogos/infrastructure/catalogos-api";
import { CatalogoPanel } from "../components/catalogo-panel";
import { columnaCatalogo, columnaEstado } from "../components/columna-catalogo";
import { useListaCatalogo } from "../hooks/use-lista-catalogo";
import { BancoForm } from "../forms/banco-form";
import { CuentaBancariaForm } from "../forms/cuenta-bancaria-form";

type Pestana = "cuentas" | "bancos";

const COLUMNAS_CUENTAS = [
  columnaCatalogo<CuentaBancaria>("banco_nombre", "BANCO", (registro) => registro.bancoNombre ?? ""),
  columnaCatalogo<CuentaBancaria>("numero_cuenta", "NÚMERO DE CUENTA", (registro) => registro.numeroCuenta),
  columnaCatalogo<CuentaBancaria>("tipo", "TIPO", (registro) => registro.tipo),
  columnaCatalogo<CuentaBancaria>("saldo", "SALDO", (registro) => registro.saldo, (registro) => formatearDinero(registro.saldo)),
  columnaEstado<CuentaBancaria>(),
];

const CAMPOS_FILTRO_CUENTAS = [
  { key: "banco_nombre", label: "Banco", type: "text" as const },
  { key: "numero_cuenta", label: "Número de cuenta", type: "text" as const },
  {
    key: "tipo",
    label: "Tipo",
    type: "enum" as const,
    options: [
      { value: "AHORROS", label: "Ahorros" },
      { value: "CORRIENTE", label: "Corriente" },
    ],
  },
  { key: "saldo", label: "Saldo", type: "number" as const },
];

const COLUMNAS_BANCOS = [
  columnaCatalogo<Banco>("nombre", "NOMBRE", (registro) => registro.nombre),
  columnaEstado<Banco>(),
];

const CAMPOS_FILTRO_BANCOS = [{ key: "nombre", label: "Nombre", type: "text" as const }];

/** Página de CUENTAS BANCARIAS con pestañas CUENTAS BANCARIAS y BANCOS. */
export function CuentasBancariasPage() {
  const [pestana, setPestana] = useState<Pestana>("cuentas");
  const bancos = useListaCatalogo(bancosApi);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader title="Cuentas bancarias" description="Cuentas de la empresa y el catálogo de bancos." />
      <Tabs value={pestana} onValueChange={(valor) => setPestana(valor === "bancos" ? "bancos" : "cuentas")} className="flex min-h-0 flex-1 flex-col gap-4">
        <TabsList>
          <TabsTrigger value="cuentas">Cuentas bancarias</TabsTrigger>
          <TabsTrigger value="bancos">Bancos</TabsTrigger>
        </TabsList>
        <TabsContent value="cuentas" className="flex min-h-0 flex-1 flex-col pt-4">
          <Suspense fallback={null}>
            <CatalogoPanel<CuentaBancaria, CuentaBancariaInput>
              tableId="catalogos-cuentas-bancarias"
              urlPrefix="c_"
              etiqueta="Cuenta bancaria"
              recurso={cuentasBancariasApi}
              columnas={COLUMNAS_CUENTAS}
              camposFiltro={CAMPOS_FILTRO_CUENTAS}
              conAcciones
              campos={(registro) => [
                { etiqueta: "Banco", valor: registro.bancoNombre },
                { etiqueta: "Número de cuenta", valor: registro.numeroCuenta },
                { etiqueta: "Tipo", valor: registro.tipo },
                { etiqueta: "Saldo", valor: formatearDinero(registro.saldo) },
              ]}
              nombreRegistro={(registro) => `${registro.bancoNombre ?? ""} ${registro.numeroCuenta}`}
              formulario={(props) => <CuentaBancariaForm {...props} bancos={bancos.data ?? []} />}
            />
          </Suspense>
        </TabsContent>
        <TabsContent value="bancos" className="flex min-h-0 flex-1 flex-col pt-4">
          <Suspense fallback={null}>
            <CatalogoPanel<Banco, BancoInput>
              tableId="catalogos-bancos"
              urlPrefix="b_"
              etiqueta="Banco"
              recurso={bancosApi}
              columnas={COLUMNAS_BANCOS}
              camposFiltro={CAMPOS_FILTRO_BANCOS}
              conAcciones
              campos={(registro) => [{ etiqueta: "Nombre", valor: registro.nombre }]}
              nombreRegistro={(registro) => registro.nombre}
              formulario={(props) => <BancoForm {...props} />}
            />
          </Suspense>
        </TabsContent>
      </Tabs>
    </div>
  );
}
