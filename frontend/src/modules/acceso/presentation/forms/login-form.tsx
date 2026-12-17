"use client";

import { FormEvent, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Loader2 } from "lucide-react";
import { Button } from "@/shared/components/ui/button";
import { Input } from "@/shared/components/ui/input";
import { NOMBRE_SISTEMA } from "@/shared/lib/brand";
import { useSesionContext } from "@/modules/acceso/presentation/state/sesion-context";
import { PasswordInput } from "../components/password-input";
import { PILL_INPUT_CLASS, PillField } from "../components/pill-field";

export function LoginForm() {
  const { login, cargando } = useSesionContext();
  const [identificador, setIdentificador] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (identificador.includes("@")) {
      const emailRegex = /^[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,6}$/;
      if (!emailRegex.test(identificador)) {
        setError("El formato del correo electrónico no es válido");
        return;
      }
    }
    try {
      await login(identificador, contrasena);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Credenciales inválidas");
    }
  }

  return (
    <form noValidate onSubmit={onSubmit} className="flex flex-col gap-6">
      <div className="flex flex-col">
        <h1 className="mb-3 font-heading text-[clamp(30px,3vw,40px)] leading-[1.1] font-bold tracking-[-0.02em] text-foreground">
          Bienvenido a {NOMBRE_SISTEMA}
        </h1>
        <p className="text-sm text-muted-foreground">Ingresa con tu correo o usuario para continuar.</p>
      </div>

      <AnimatePresence>
        {error && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            role="alert"
            className="rounded-lg border border-destructive/30 bg-status-danger-bg p-3"
          >
            <p className="text-sm font-medium text-status-danger-fg">{error}</p>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex flex-col gap-5">
        <PillField id="identificador" label="Correo o usuario">
          <Input
            id="identificador"
            name="identificador"
            autoComplete="username"
            autoFocus
            placeholder="usuario@empresa.com"
            required
            className={PILL_INPUT_CLASS}
            value={identificador}
            onChange={(event) => {
              setIdentificador(event.target.value.replace(/[, ]/g, ""));
              if (error) setError(null);
            }}
          />
        </PillField>

        <PillField
          id="contrasena"
          label="Contraseña"
          action={
            <button
              type="button"
              className="text-[13px] leading-[18px] font-medium text-primary underline-offset-4 hover:underline focus-visible:underline focus-visible:outline-none"
            >
              ¿Olvidaste tu contraseña?
            </button>
          }
        >
          <PasswordInput
            id="contrasena"
            name="contrasena"
            autoComplete="current-password"
            placeholder="••••••••"
            required
            className={PILL_INPUT_CLASS}
            value={contrasena}
            onChange={(event) => {
              setContrasena(event.target.value);
              if (error) setError(null);
            }}
          />
        </PillField>
      </div>

      <Button
        type="submit"
        disabled={cargando}
        className="mt-2 h-14 w-full gap-2.5 rounded-full bg-primary font-heading text-base font-semibold text-primary-foreground hover:bg-primary-hover"
      >
        {cargando ? (
          <>
            <Loader2 className="animate-spin" aria-hidden="true" />
            Ingresando…
          </>
        ) : (
          "Ingresar"
        )}
      </Button>

      <div className="flex flex-col items-center gap-1 text-center text-xs text-muted-foreground">
        <p>¿Problemas para ingresar? Contacta a soporte.</p>
        <p>© 2026 INJOE CONTBILL</p>
      </div>
    </form>
  );
}
