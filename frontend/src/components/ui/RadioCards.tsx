import { Radio } from "@base-ui/react/radio";
import { RadioGroup } from "@base-ui/react/radio-group";
import { useId, type ReactNode } from "react";
import { Icon, type IconName } from "../Icon.tsx";
import { cn } from "./cn.ts";

interface Choice<Value extends string> {
  value: Value;
  label: string;
  /** What choosing it means. */
  text?: ReactNode;
  icon?: IconName;
}

interface RadioCardsProps<Value extends string> {
  label: string;
  /** For a group whose heading says the same already. */
  isLabelHidden?: boolean;
  options: readonly Choice<Value>[];
  /** Null while nothing is chosen. */
  value: Value | null;
  onChange: (value: Value) => void;
  className?: string;
}

/** One of a few, where each needs a word of explanation. The arrow keys move between them. */
export function RadioCards<Value extends string>({
  label,
  isLabelHidden = false,
  options,
  value,
  onChange,
  className,
}: RadioCardsProps<Value>) {
  const id = useId();
  return (
    <div className="grid w-full min-w-0 gap-2">
      <span id={id} className={isLabelHidden ? "visually-hidden" : "font-semibold"}>
        {label}
      </span>
      <RadioGroup
        aria-labelledby={id}
        value={value}
        onValueChange={(next) => {
          if (next !== null) onChange(next);
        }}
        className={cn("grid gap-2.5", className)}
        data-slot="radio-cards"
      >
        {options.map((option) => (
          <label
            key={option.value}
            className={cn(
              option.text ? "items-start" : "items-center",
              "group relative flex min-h-12 min-w-0 cursor-pointer gap-3 rounded-xl border bg-background px-4 py-3.5 shadow-xs/5",
              "transition-[background-color,border-color,box-shadow] duration-150 hover:border-edge hover:bg-muted",
              "has-data-checked:border-accent has-data-checked:bg-selected has-data-checked:ring-1 has-data-checked:ring-accent",
              "has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring",
            )}
          >
            {option.icon && (
              <span className="inline-flex text-muted-foreground transition-colors duration-150 group-has-data-checked:text-accent">
                <Icon name={option.icon} />
              </span>
            )}
            <span className="grid min-w-0 flex-1 gap-0.5 wrap-anywhere">
              <span className="font-semibold">{option.label}</span>
              {option.text && (
                <span className="text-[0.8125rem] text-muted-foreground">{option.text}</span>
              )}
            </span>
            <Radio.Root
              value={option.value}
              className="inline-flex size-4.5 shrink-0 items-center justify-center rounded-full border-[1.5px] border-input bg-background outline-none data-checked:border-accent data-checked:bg-accent"
              data-slot="radio"
            >
              <Radio.Indicator className="size-1.5 rounded-full bg-white transition-transform duration-150 ease-out data-ending-style:scale-0 data-starting-style:scale-0 data-unchecked:hidden motion-reduce:transition-none" />
            </Radio.Root>
          </label>
        ))}
      </RadioGroup>
    </div>
  );
}
