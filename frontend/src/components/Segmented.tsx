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
  return (
    <div className={look} role="group" aria-label={label}>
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
