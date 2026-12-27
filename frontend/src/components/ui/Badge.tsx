import type { ComponentProps } from "react";
import { cn } from "./cn.ts";

const VARIANTS = {
  outline: "border-edge bg-background text-foreground",
  muted: "border-transparent bg-muted text-muted-foreground",
  info: "border-transparent bg-info text-info-foreground",
} as const;

/** A short fact about a thing. What state it is in is a `Tag`. */
export function Badge({
  className,
  variant = "outline",
  ...props
}: ComponentProps<"span"> & { variant?: keyof typeof VARIANTS }) {
  return (
    <span
      className={cn(
        "inline-flex min-h-6 max-w-full items-center gap-1.5 rounded-md border px-2 text-[0.8125rem] font-medium [&_svg]:size-3.5",
        VARIANTS[variant],
        className,
      )}
      data-slot="badge"
      {...props}
    />
  );
}
