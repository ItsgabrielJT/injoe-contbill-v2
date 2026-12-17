"use client";

import type { ReactNode } from "react";
import {
  Drawer,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/shared/components/ui/drawer";
import { cn } from "@/shared/lib/utils";

export type AppDrawerWidth = "sm" | "md" | "lg" | "xl";

const WIDTH_CLASSES: Record<AppDrawerWidth, string> = {
  sm: "w-[min(100vw,24rem)]",
  md: "w-[min(100vw,32rem)]",
  lg: "w-[min(100vw,44rem)]",
  xl: "w-[min(90vw,75rem)]",
};

export interface AppDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  side?: "right" | "left";
  width?: AppDrawerWidth;
  children: ReactNode;
  footer?: ReactNode;
}

/** Panel lateral (derecha o izquierda) sobre ui/drawer con swipeDirection. */
export function AppDrawer({
  open,
  onOpenChange,
  title,
  description,
  side = "right",
  width = "md",
  children,
  footer,
}: AppDrawerProps) {
  return (
    <Drawer open={open} onOpenChange={onOpenChange} swipeDirection={side}>
      <DrawerContent
        className={cn(
          "flex flex-col gap-0 p-0 max-sm:m-0 max-sm:h-dvh max-sm:max-h-dvh max-sm:w-screen max-sm:max-w-none max-sm:rounded-none",
          WIDTH_CLASSES[width],
        )}
      >
        <DrawerHeader className="border-b border-border px-5 py-4 text-left">
          <DrawerTitle className="text-base font-semibold">{title}</DrawerTitle>
          {description ? <DrawerDescription>{description}</DrawerDescription> : null}
        </DrawerHeader>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
        {footer ? <DrawerFooter className="border-t border-border px-5 py-3">{footer}</DrawerFooter> : null}
      </DrawerContent>
    </Drawer>
  );
}
