import { Collapsible as CollapsiblePrimitive } from "@base-ui/react/collapsible";
import type { ReactNode } from "react";
import { Icon } from "../Icon.tsx";

/** Details that most people do not need, behind one line. */
export function Collapsible({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <CollapsiblePrimitive.Root className="min-w-0" data-slot="collapsible">
      <CollapsiblePrimitive.Trigger className="flex min-h-(--control) w-full items-center justify-between gap-3 rounded-lg text-left font-medium [&_svg]:transition-transform [&_svg]:duration-200 data-panel-open:[&>svg]:rotate-180 motion-reduce:[&_svg]:transition-none">
        <span className="flex min-w-0 items-center gap-2 wrap-anywhere">{title}</span>
        <Icon name="down" look="small" />
      </CollapsiblePrimitive.Trigger>
      <CollapsiblePrimitive.Panel className="h-(--collapsible-panel-height) overflow-clip transition-[height] duration-200 ease-out data-ending-style:h-0 data-starting-style:h-0 motion-reduce:transition-none">
        {children}
      </CollapsiblePrimitive.Panel>
    </CollapsiblePrimitive.Root>
  );
}
