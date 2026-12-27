import { useLayoutEffect, useRef } from "react";

interface SegmentedProps<Value extends string> {
  /** Names the group for screen readers. */
  label: string;
  options: readonly { value: Value; label: string; count?: number | undefined }[];
  /** Null when what is shown is none of them. */
  value: Value | null;
  onChange: (value: Value) => void;
  /** "views" for the bar of a screen. */
  look?: "segmented" | "views";
}

/** A few choices side by side, at most one of them on. It scrolls sideways when there is no room. */
export function Segmented<Value extends string>({
  label,
  options,
  value,
  onChange,
  look = "segmented",
}: SegmentedProps<Value>) {
  const group = useRef<HTMLDivElement>(null);
  // On a phone the choice can start beyond the edge. It moves only sideways, never the page.
  useLayoutEffect(() => {
    const row = group.current;
    const chosen = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!row || !chosen || row.scrollWidth <= row.clientWidth) return;
    const { left, right } = chosen.getBoundingClientRect();
    const edge = row.getBoundingClientRect();
    if (left < edge.left || right > edge.right) {
      row.scrollLeft += left - edge.left - (row.clientWidth - chosen.offsetWidth) / 2;
    }
  }, [value]);
  return (
    <div ref={group} className={look} role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
          {option.count !== undefined && <span className="view-count">{option.count}</span>}
        </button>
      ))}
    </div>
  );
}
