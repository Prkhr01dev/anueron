import { sharesOf, type PartOfWhole } from "./parts.ts";

interface ShareBarProps {
  parts: readonly PartOfWhole[];
  /** What the parts are taken from. By default they are the whole. */
  whole?: number;
  /** Where the bar is the picture of its card, not a detail of a row. */
  isThick?: boolean;
}

/** Repeats numbers that are written beside it, so screen readers skip it. */
export function ShareBar({ parts, whole, isThick = false }: ShareBarProps) {
  const shares = sharesOf(parts, whole);
  const names = ["share-bar", isThick && "thick", shares.length > 1 && "parted"];
  return (
    <svg
      className={names.filter(Boolean).join(" ")}
      viewBox="0 0 100 8"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <rect className="data rest" width="100" height="8" />
      {shares.map(({ look, start, width }) => (
        <rect key={look} className={`data ${look}`} x={start} width={width} height="8" />
      ))}
    </svg>
  );
}
