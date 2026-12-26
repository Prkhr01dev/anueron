import type { Json } from "../json.ts";
import { PlainText } from "./PlainText.tsx";
import { findSpoken } from "./spoken.ts";

interface SpokenValueProps {
  /** What somebody said. */
  text: string;
  value: Json;
  unit?: string | null;
}

/** Somebody's words, with a line under the value where it stands in them, and nowhere else. */
export function SpokenValue({ text, value, unit }: SpokenValueProps) {
  const span = findSpoken(text, value, unit);
  if (!span) return <PlainText text={text} />;
  return (
    <span lang={/\p{Script=Devanagari}/u.test(text) ? "hi" : undefined}>
      {text.slice(0, span.from)}
      <mark>{text.slice(span.from, span.to)}</mark>
      {text.slice(span.to)}
    </span>
  );
}
