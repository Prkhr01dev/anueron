import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";
import { cn } from "./ui/cn.ts";

/** How far something with a fixed order is. On a phone only the current step has its name. */
export function Steps({ steps, current }: { steps: readonly string[]; current: number }) {
  return (
    <ol className="flex w-full items-center gap-2 sm:gap-3">
      {steps.map((step, index) => (
        <li
          key={step}
          aria-current={index === current ? "step" : undefined}
          className={cn(
            "flex items-center gap-2 sm:gap-3",
            index < steps.length - 1 && "flex-1",
            index === current ? "font-semibold" : "text-muted-foreground",
          )}
        >
          <StepMark number={index + 1} isDone={index < current} isCurrent={index === current} />
          <span className={cn("whitespace-nowrap", index !== current && "max-sm:sr-only")}>
            {step}
          </span>
          {index < current && <span className="visually-hidden">{strings.common.stepDone}</span>}
          {index < steps.length - 1 && (
            <span
              className={cn(
                "h-px min-w-4 flex-1 transition-colors duration-300",
                index < current ? "bg-primary" : "bg-edge",
              )}
            />
          )}
        </li>
      ))}
    </ol>
  );
}

interface StepMarkProps {
  number: number;
  isDone?: boolean;
  isCurrent?: boolean;
}

/** Its number, or a tick once it is done. */
export function StepMark({ number, isDone = false, isCurrent = false }: StepMarkProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-flex size-6 shrink-0 items-center justify-center rounded-full border-[1.5px] font-sans text-xs font-semibold tracking-normal transition-colors duration-200",
        isDone || isCurrent
          ? "border-primary bg-primary text-primary-foreground"
          : "border-edge bg-background text-muted-foreground",
      )}
    >
      {isDone ? <Icon name="check" look="small" /> : number}
    </span>
  );
}
