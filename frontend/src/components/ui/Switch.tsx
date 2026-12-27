import { Switch as SwitchPrimitive } from "@base-ui/react/switch";

interface SwitchProps {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}

/** On or off, with its label beside it. */
export function Switch({ label, checked, onChange }: SwitchProps) {
  return (
    <label className="flex min-h-(--control) w-fit cursor-pointer items-center gap-3">
      <SwitchPrimitive.Root
        checked={checked}
        onCheckedChange={(next) => onChange(next)}
        className="inline-flex h-5 w-8.5 shrink-0 cursor-pointer items-center rounded-full bg-input p-0.5 transition-colors duration-200 data-checked:bg-accent"
        data-slot="switch"
      >
        <SwitchPrimitive.Thumb className="block size-4 rounded-full bg-white shadow-sm transition-transform duration-150 ease-out data-checked:translate-x-3.5 motion-reduce:transition-none" />
      </SwitchPrimitive.Root>
      {label}
    </label>
  );
}
