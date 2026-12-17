import type { ComponentProps, ReactNode } from "react";
import { Loader2Icon } from "lucide-react";
import { Button } from "@/shared/components/ui/button";
import { usePermissions } from "@/shared/permissions";
import { cn } from "@/shared/lib/utils";

type UiButtonProps = ComponentProps<typeof Button>;

export type AppButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger" | "success";
export type AppButtonSize = "sm" | "md" | "lg";

export interface AppButtonProps extends Omit<UiButtonProps, "variant" | "size"> {
  /** Estilo visual: primary usa la marca; danger y success usan tokens semánticos. */
  variant?: AppButtonVariant;
  size?: AppButtonSize;
  /** Muestra spinner, deshabilita el botón y conserva el texto. */
  loading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
  /** Permiso requerido para mostrar el botón. Si el usuario no lo tiene, no se renderiza. Sin valor, no exige permiso. */
  permission?: string | string[];
}

const VARIANT_STYLES: Record<
  AppButtonVariant,
  { variant: "default" | "secondary" | "outline" | "ghost"; className: string }
> = {
  primary: { variant: "default", className: "" },
  secondary: { variant: "secondary", className: "" },
  outline: { variant: "outline", className: "bg-white" },
  ghost: { variant: "ghost", className: "" },
  danger: { variant: "default", className: "bg-destructive text-white hover:bg-destructive/90" },
  success: { variant: "default", className: "bg-success text-white hover:bg-success/90" },
};

const SIZE_STYLES: Record<AppButtonSize, { size: "sm" | "default" | "lg"; className: string }> = {
  sm: { size: "sm", className: "" },
  md: { size: "default", className: "h-10 px-4 text-sm" },
  lg: { size: "lg", className: "h-11 px-6 text-sm" },
};

/** Botón de la app sobre ui/button, con variantes de marca, spinner y iconos. */
export function AppButton({
  variant = "primary",
  size = "md",
  loading = false,
  leftIcon,
  rightIcon,
  permission,
  disabled,
  className,
  children,
  ...props
}: AppButtonProps) {
  const { canAny } = usePermissions();
  if (permission !== undefined && !canAny(Array.isArray(permission) ? permission : [permission])) {
    return null;
  }

  const variantStyle = VARIANT_STYLES[variant];
  const sizeStyle = SIZE_STYLES[size];

  return (
    <Button
      {...props}
      variant={variantStyle.variant}
      size={sizeStyle.size}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn("uppercase", variantStyle.className, sizeStyle.className, className)}
    >
      {loading ? <Loader2Icon className="animate-spin" aria-hidden="true" /> : leftIcon}
      {children}
      {rightIcon}
    </Button>
  );
}
