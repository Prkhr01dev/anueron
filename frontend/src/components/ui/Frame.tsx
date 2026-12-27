import type { ComponentProps } from "react";
import { cn } from "./cn.ts";

/** A soft tray that holds one or more white panels, with a heading or a footer on the tray. */
export function Frame({ className, ...props }: ComponentProps<"section">) {
  return (
    <section
      className={cn("relative flex min-w-0 flex-col gap-1 rounded-2xl bg-muted p-1", className)}
      data-slot="frame"
      {...props}
    />
  );
}

export function FramePanel({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "relative min-w-0 rounded-xl border bg-background bg-clip-padding p-5 shadow-xs/5 max-sm:p-4",
        className,
      )}
      data-slot="frame-panel"
      {...props}
    />
  );
}

export function FrameHeader({ className, ...props }: ComponentProps<"header">) {
  return (
    <header
      className={cn(
        "flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2.5",
        className,
      )}
      data-slot="frame-header"
      {...props}
    />
  );
}

export function FrameTitle({ className, children, ...props }: ComponentProps<"h2">) {
  return (
    <h2 className={cn("font-sans text-sm font-semibold tracking-normal", className)} {...props}>
      {children}
    </h2>
  );
}

export function FrameFooter({ className, ...props }: ComponentProps<"footer">) {
  return (
    <footer
      className={cn("px-4 py-3 text-[0.8125rem] text-muted-foreground", className)}
      data-slot="frame-footer"
      {...props}
    />
  );
}
