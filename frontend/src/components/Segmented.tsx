import { useEffect, useLayoutEffect, useRef, useState } from "react";

/** How much of a cut edge fades, in pixels. The same as in `controls.css`. */
const FADE = 24;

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
  const [cut, setCut] = useState("");
  // On a phone the choice can start beyond the edge. It moves only sideways, never the page.
  useLayoutEffect(() => {
    const row = group.current;
    const chosen = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!row || !chosen || row.scrollWidth <= row.clientWidth) return;
    const { left, right } = chosen.getBoundingClientRect();
    const edge = row.getBoundingClientRect();
    if (left < edge.left + FADE || right > edge.right - FADE) {
      row.scrollLeft += left - edge.left - (row.clientWidth - chosen.offsetWidth) / 2;
    }
  }, [value]);
  useEffect(() => {
    const row = group.current;
    if (!row) return;
    const look = () => setCut(cutEdges(row));
    // It looks once at the start too. The buttons grow when their numbers arrive.
    const sizes = new ResizeObserver(look);
    for (const each of [row, ...row.children]) sizes.observe(each);
    row.addEventListener("scroll", look, { passive: true });
    return () => {
      sizes.disconnect();
      row.removeEventListener("scroll", look);
    };
  }, [options.length]);
  return (
    <div ref={group} className={`${look} ${cut}`} role="group" aria-label={label}>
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

/** The classes for the edges beyond which there is more. */
function cutEdges({ scrollLeft, scrollWidth, clientWidth }: HTMLElement): string {
  const isCutBefore = scrollLeft > 1;
  const isCutAfter = scrollLeft < scrollWidth - clientWidth - 1;
  return `${isCutBefore ? "cut-before" : ""} ${isCutAfter ? "cut-after" : ""}`.trim();
}
