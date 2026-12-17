"use client";

import * as React from "react";
import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cn } from "@/shared/lib/utils";
import { buttonClasses, type ButtonSize, type ButtonVariant } from "./button";

type KitButtonProps = ButtonPrimitive.Props & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

/**
 * Botón de kit sobre base-ui: acepta `render` para delegar el elemento (triggers, cierres,
 * chips). Usar solo donde haga falta `render`; el resto usa Button nativo de ui/button.tsx.
 */
export const KitButton = React.forwardRef<HTMLButtonElement, KitButtonProps>(
  ({ className, variant = "default", size = "default", ...props }, ref) => {
    return (
      <ButtonPrimitive
        ref={ref}
        data-slot="button"
        className={cn(buttonClasses(variant, size), className)}
        {...props}
      />
    );
  },
);

KitButton.displayName = "KitButton";
