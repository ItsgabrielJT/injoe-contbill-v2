"use client";

import { LoginForm } from "@/modules/acceso/presentation/forms/login-form";
import { AuthShell } from "@/modules/acceso/presentation/components/auth-shell";
import { AuthSlide } from "@/modules/acceso/presentation/components/auth-slide";

export function LoginPage() {
  return (
    <AuthShell variant="auth">
      <AuthSlide>
        <LoginForm />
      </AuthSlide>
    </AuthShell>
  );
}
