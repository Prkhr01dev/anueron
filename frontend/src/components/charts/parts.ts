/** The colour of a part of a whole. Each has a class in charts.css. */
export type Look =
  | "completed"
  | "ended_early"
  | "not_reached"
  | "processing"
  | "unclear"
  | "cancelled"
  | "waiting"
  | "pressing"
  | "approved"
  | "rest";

export interface PartOfWhole {
  look: Look;
  count: number;
}

export interface Share {
  look: Look;
  /** Both in percent of the bar. */
  start: number;
  width: number;
}

/** A part that is there can be seen, however small it is. */
const LEAST = 2;

export function totalOf(parts: readonly PartOfWhole[]): number {
  return parts.reduce((sum, { count }) => sum + count, 0);
}

/** Where each part of a bar starts and ends. What the parts leave of the whole stays free. */
export function sharesOf(parts: readonly PartOfWhole[], whole = totalOf(parts)): Share[] {
  const drawn = parts.filter(({ count }) => count > 0);
  const all = Math.max(whole, totalOf(drawn));
  const wanted = drawn.map(({ count }) => (count / all) * 100);
  const used = wanted.reduce((sum, width) => sum + width, 0);
  const large = wanted.filter((width) => width > LEAST);
  const forLarge = used - LEAST * (wanted.length - large.length);
  const scale = forLarge / large.reduce((sum, width) => sum + width, 0);
  let start = 0;
  return drawn.map(({ look }, index) => {
    const own = wanted[index] ?? 0;
    const width = own > LEAST ? own * scale : LEAST;
    const share = { look, start, width };
    start += width;
    return share;
  });
}
