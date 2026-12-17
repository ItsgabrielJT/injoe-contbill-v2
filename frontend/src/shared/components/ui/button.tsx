import * as React from "react";
import { cn } from "@/shared/lib/utils";

export type ButtonVariant = "default" | "ghost" | "outline" | "destructive" | "secondary" | "link";
export type ButtonSize = "default" | "sm" | "lg" | "xs" | "icon" | "icon-xs" | "icon-sm" | "icon-lg";

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

/** Clases de variante y tamaño. Compartidas con KitButton (ui/kit-button.tsx). */
export function buttonClasses(variant: ButtonVariant = "default", size: ButtonSize = "default"): string {
  return cn(
    "inline-flex items-center justify-center rounded-md text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50",
    variant === "default" && "bg-primary text-primary-foreground hover:bg-primary-dark",
    variant === "ghost" && "hover:bg-primary/10 text-foreground",
    variant === "outline" && "border border-border bg-background hover:bg-muted",
    variant === "destructive" && "bg-destructive text-destructive-foreground hover:opacity-90",
    variant === "secondary" && "bg-secondary text-secondary-foreground hover:bg-secondary/80",
    variant === "link" && "text-primary underline-offset-4 hover:underline",
    size === "default" && "h-10 px-4 py-2",
    size === "sm" && "h-8 px-2",
    size === "lg" && "h-11 px-6",
    size === "xs" && "h-6 gap-1 rounded-md px-2 text-xs [&_svg:not([class*='size-'])]:size-3",
    size === "icon" && "h-9 w-9 p-0",
    size === "icon-xs" && "size-6 rounded-md p-0 [&_svg:not([class*='size-'])]:size-3",
    size === "icon-sm" && "size-7 rounded-md p-0",
    size === "icon-lg" && "size-9 p-0",
  );
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", size = "default", ...props }, ref) => {
    return <button ref={ref} data-slot="button" className={cn(buttonClasses(variant, size), className)} {...props} />;
  },
);

Button.displayName = "Button";
