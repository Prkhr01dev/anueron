import type { ReactNode } from "react";
import { cn } from "../../components/ui/cn.ts";

type Look = "waiting" | "connecting" | "on";

interface CallStageProps {
  look: Look;
  /** At the top: what this is, and how the call stands. */
  head: ReactNode;
  children: ReactNode;
}

/** Where a call happens. Dark, as everything that is a voice here. */
export function CallStage({ look, head, children }: CallStageProps) {
  return (
    <section className="flex min-h-[30rem] min-w-0 flex-col rounded-2xl bg-night p-6 text-white max-sm:min-h-[26rem] max-sm:p-5 [&_:focus-visible]:outline-white">
      <header className="flex min-h-8 flex-wrap items-center justify-between gap-3">{head}</header>
      <div className="flex flex-1 flex-col items-center justify-center gap-6 py-6 text-center">
        <CallMark look={look} />
        {children}
      </div>
    </section>
  );
}

/** Shows only how the call stands. It does not follow the sound. */
function CallMark({ look }: { look: Look }) {
  return (
    <svg
      className={cn("stage-mark max-sm:h-14 max-sm:w-26", look)}
      viewBox="0 0 120 64"
      width="168"
      height="90"
      aria-hidden="true"
    >
      {[12, 24, 40, 56, 32, 56, 40, 24, 12].map((height, index) => (
        <path key={index} d={`M${8 + index * 13} ${32 - height / 2}v${height}`} />
      ))}
    </svg>
  );
}
