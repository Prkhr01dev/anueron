import { Meter as MeterPrimitive } from "@base-ui/react/meter";

interface MeterProps {
  /** What is measured, for whoever cannot see it. */
  label: string;
  value: number;
  max: number;
  /** The measure in words. */
  text: string;
}

/** How much of a whole. The words that say the same stand beside it. */
export function Meter({ label, value, max, text }: MeterProps) {
  return (
    <MeterPrimitive.Root
      aria-label={label}
      aria-valuetext={text}
      value={value}
      max={max}
      className="w-full"
      data-slot="meter"
    >
      <MeterPrimitive.Track className="block h-2 w-full overflow-hidden rounded-full bg-border">
        <MeterPrimitive.Indicator className="rounded-full bg-accent transition-[width] duration-300 ease-out motion-reduce:transition-none" />
      </MeterPrimitive.Track>
    </MeterPrimitive.Root>
  );
}
