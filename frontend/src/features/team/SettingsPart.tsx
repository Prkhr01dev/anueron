import { useId, type ReactNode } from "react";
import { Frame, FramePanel } from "../../components/ui/Frame.tsx";

interface SettingsPartProps {
  title: string;
  note: string;
  children: ReactNode;
}

/** What it is about on the left, what can be changed on the right. Under each other on phones. */
export function SettingsPart({ title, note, children }: SettingsPartProps) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className="grid items-start gap-x-10 gap-y-3 border-t pt-7 sm:grid-cols-[15rem_minmax(0,1fr)]"
    >
      <div className="grid gap-1 sm:pt-3">
        <h2 id={id} className="font-sans text-base font-semibold tracking-normal">
          {title}
        </h2>
        <p className="text-[0.8125rem] text-muted-foreground">{note}</p>
      </div>
      <Frame>
        <FramePanel className="grid gap-5">{children}</FramePanel>
      </Frame>
    </section>
  );
}
