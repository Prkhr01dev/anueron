export type Tone = "neutral" | "info" | "good" | "attention" | "danger";

/** A status. The words carry the meaning; the colour only repeats it. */
export function Tag({ tone = "neutral", text }: { tone?: Tone; text: string }) {
  return <span className={`tag ${tone}`}>{text}</span>;
}
