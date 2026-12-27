import { Accordion as AccordionPrimitive } from "@base-ui/react/accordion";
import type { ReactNode } from "react";
import { Icon } from "../Icon.tsx";
import { cn } from "./cn.ts";

export function Accordion({ className, ...props }: AccordionPrimitive.Root.Props) {
  return (
    <AccordionPrimitive.Root
      className={cn("grid gap-2", className)}
      data-slot="accordion"
      {...props}
    />
  );
}

interface AccordionItemProps {
  value: number | string;
  /** What it says while it is closed. */
  summary: ReactNode;
  children: ReactNode;
}

/**
 * Its fields stay in the page while it is closed, so the browser still checks them. Whoever uses
 * it opens an item whose field was refused.
 */
export function AccordionItem({ value, summary, children }: AccordionItemProps) {
  return (
    <AccordionPrimitive.Item
      value={value}
      className="min-w-0 rounded-xl border bg-background transition-colors duration-150 data-open:border-edge"
      data-slot="accordion-item"
    >
      <AccordionPrimitive.Header className="flex">
        <AccordionPrimitive.Trigger
          className="group flex min-h-14 min-w-0 flex-1 items-center gap-3 rounded-xl px-4 py-2.5 text-left font-sans font-normal hover:bg-muted"
          data-slot="accordion-trigger"
        >
          {summary}
          <Icon name="down" look="small" />
        </AccordionPrimitive.Trigger>
      </AccordionPrimitive.Header>
      <AccordionPrimitive.Panel
        keepMounted
        hiddenUntilFound
        className="h-(--accordion-panel-height) overflow-clip transition-[height] duration-200 ease-out data-ending-style:h-0 data-starting-style:h-0 motion-reduce:transition-none"
        data-slot="accordion-panel"
      >
        <div className="border-t px-4 pt-4 pb-5">{children}</div>
      </AccordionPrimitive.Panel>
    </AccordionPrimitive.Item>
  );
}
