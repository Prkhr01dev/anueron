import { useId, type ReactNode } from "react";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Dialog } from "./Dialog.tsx";
import type { Option } from "./Field.tsx";

export interface FilterGroup {
  label: string;
  options: readonly Option[];
  /** Null when what is shown is none of them. */
  value: string | null;
  onChange: (value: string) => void;
  /** After the choices, such as a calendar for other days. */
  more?: ReactNode;
}

interface FilterSheetProps {
  groups: readonly FilterGroup[];
  onClose: () => void;
}

/** The filters of a page on a phone. Each choice works at once, so there is nothing to apply. */
export function FilterSheet({ groups, onClose }: FilterSheetProps) {
  return (
    <Dialog title={strings.filterSheet.title} onClose={onClose}>
      <div className="stack filter-sheet">
        {groups.map((group) => (
          <Group key={group.label} {...group} />
        ))}
        <div className="actions">
          <Button look="dark" onClick={onClose}>
            {strings.filterSheet.done}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

function Group({ label, options, value, onChange, more }: FilterGroup) {
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <h3 id={id}>{label}</h3>
      <div className="picks">
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            className="button quiet"
            aria-pressed={option.value === value}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        ))}
        {more}
      </div>
    </section>
  );
}
