import type { Metadata } from "next";
import localFont from "next/font/local";
import { AuthGuard } from "@/modules/acceso/presentation/guards/auth-guard";
import { SesionProvider } from "@/modules/acceso/presentation/state/sesion-context";
import { AppProviders } from "@/shared/components/providers/app-providers";
import { QueryCacheSync } from "@/shared/components/providers/query-cache-sync";
import { DESCRIPCION_SISTEMA, LOGO_SISTEMA, NOMBRE_SISTEMA } from "@/shared/lib/brand";
import "./globals.css";

const inter = localFont({
  src: "./fonts/inter-latin-var.woff2",
  weight: "100 900",
  style: "normal",
  variable: "--font-inter",
  display: "swap",
});

const jakarta = localFont({
  src: "./fonts/plus-jakarta-sans-latin-var.woff2",
  weight: "200 800",
  style: "normal",
  variable: "--font-jakarta",
  display: "swap",
});

export const metadata: Metadata = {
  title: NOMBRE_SISTEMA,
  description: DESCRIPCION_SISTEMA,
  applicationName: NOMBRE_SISTEMA,
  icons: {
    icon: [{ url: LOGO_SISTEMA, type: "image/png" }],
    shortcut: LOGO_SISTEMA,
    apple: LOGO_SISTEMA,
  },
  other: {
    google: "notranslate",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" translate="no" className={`notranslate ${inter.variable} ${jakarta.variable}`}>
      <body className="notranslate">
        <AppProviders>
          <SesionProvider>
            <QueryCacheSync />
            <AuthGuard>{children}</AuthGuard>
          </SesionProvider>
        </AppProviders>
      </body>
    </html>
  );
}
