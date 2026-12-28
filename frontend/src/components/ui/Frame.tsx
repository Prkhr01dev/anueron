import type { ComponentProps } from "react";
import { cn } from "./cn.ts";

/** A white card like `Section`, whose heading and footer are divided from it by a line. */
export function Frame({ className, ...props }: ComponentProps<"section">) {
  return (
    <section
      className={cn("flex min-w-0 flex-col rounded-xl border bg-card", className)}
      data-slot="frame"
      {...props}
    />
  );
}

export function FramePanel({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn("relative min-w-0 p-5 max-sm:p-4", className)}
      data-slot="frame-panel"
      {...props}
    />
  );
}

export function FrameHeader({ className, ...props }: ComponentProps<"header">) {
  return (
    <header
      className={cn(
        "flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b px-5 py-3.5 max-sm:px-4",
        className,
      )}
      data-slot="frame-header"
      {...props}
    />
  );
}

export function FrameTitle({ className, children, ...props }: ComponentProps<"h2">) {
  return (
    <h2 className={cn("font-sans text-base font-semibold tracking-normal", className)} {...props}>
      {children}
    </h2>
  );
}

export function FrameFooter({ className, ...props }: ComponentProps<"footer">) {
  return (
    <footer
      className={cn("border-t px-5 py-3 text-sm text-faint max-sm:px-4", className)}
      data-slot="frame-footer"
      {...props}
    />
  );
}
