import type { ComponentProps } from "react";
import { cn } from "./cn.ts";

export function Empty({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-1 flex-col items-center justify-center gap-6 px-6 py-12 text-center text-balance sm:py-20",
        className,
      )}
      data-slot="empty"
      {...props}
    />
  );
}

const SHEET =
  "flex size-11 shrink-0 items-center justify-center rounded-lg border bg-card bg-clip-padding text-info-foreground shadow-sm/5";

/** An icon on the front of three sheets. */
export function EmptyMedia({ className, ...props }: ComponentProps<"div">) {
  return (
    <div className="relative mb-6" aria-hidden="true">
      <div
        className={cn(
          SHEET,
          "absolute bottom-px origin-bottom-left -translate-x-0.5 scale-84 -rotate-10 shadow-none",
        )}
      />
      <div
        className={cn(
          SHEET,
          "absolute bottom-px origin-bottom-right translate-x-0.5 scale-84 rotate-10 shadow-none",
        )}
      />
      <div className={cn(SHEET, "relative", className)} data-slot="empty-media" {...props} />
    </div>
  );
}

export function EmptyHeader({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn("flex max-w-sm flex-col items-center", className)}
      data-slot="empty-header"
      {...props}
    />
  );
}

export function EmptyContent({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn("flex w-full max-w-sm min-w-0 flex-col items-center gap-3", className)}
      data-slot="empty-content"
      {...props}
    />
  );
}
