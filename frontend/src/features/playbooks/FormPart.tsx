import type { ReactNode } from "react";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { cn } from "../../components/ui/cn.ts";

interface FormPartProps {
  /** The list of parts beside the form goes to it. */
  id: string;
  title: string;
  hint?: string;
  className?: string;
  children: ReactNode;
}

/** One part of the long form of a playbook. */
export function FormPart({ id, title, hint, className, children }: FormPartProps) {
  return (
    <Frame aria-labelledby={id}>
      <FrameHeader>
        <FrameTitle id={id} tabIndex={-1} className="scroll-mt-24">
          {title}
        </FrameTitle>
        {hint && <p className="w-full text-[0.8125rem] text-muted-foreground">{hint}</p>}
      </FrameHeader>
      <FramePanel className={cn("grid gap-5", className)}>{children}</FramePanel>
    </Frame>
  );
}
