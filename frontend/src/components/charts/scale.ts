/** The arithmetic of the charts, apart from their drawing. All of it counts whole things. */

/** Round numbers from zero to at least `max`, about four steps of them. */
export function ticksFor(max: number): number[] {
  const rough = Math.max(max, 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const nice = [1, 2, 5, 10].map((factor) => factor * power).find((step) => step >= rough);
  // Half a call does not exist.
  const step = Math.max(1, Math.round(nice ?? rough));
  const count = Math.ceil(Math.max(max, 1) / step);
  return Array.from({ length: count + 1 }, (_, index) => index * step);
}

export interface Bands {
  /** From one bar's left edge to the next one's. */
  step: number;
  barWidth: number;
  /** The left edge of a bar. */
  left: (index: number) => number;
  center: (index: number) => number;
}

const WIDEST_BAR = 24;

export function bandsFor(width: number, count: number): Bands {
  const step = width / count;
  const barWidth = Math.min(WIDEST_BAR, Math.max(1, step * 0.62));
  const center = (index: number) => step * (index + 0.5);
  return { step, barWidth, center, left: (index) => center(index) - barWidth / 2 };
}

/** Which bars have room for a label under them. The last day always has one. */
export function labelledBands(count: number, step: number, labelWidth: number): number[] {
  const every = Math.max(1, Math.ceil(labelWidth / step));
  return Array.from({ length: count }, (_, index) => index).filter(
    (index) => (count - 1 - index) % every === 0,
  );
}

export interface Segment<Key> {
  key: Key;
  value: number;
  /** How many are below this part. */
  below: number;
  isTop: boolean;
}

/** From the bottom up. A part of zero is not drawn. */
export function stackOf<Key extends string>(
  keys: readonly Key[],
  values: Readonly<Record<Key, number>>,
): Segment<Key>[] {
  const drawn = keys.filter((key) => values[key] > 0);
  let below = 0;
  return drawn.map((key, index) => {
    const segment = { key, value: values[key], below, isTop: index === drawn.length - 1 };
    below += values[key];
    return segment;
  });
}

/** Two parts of 1% each still have to be seen, and the gap between parts must fit. */
export function heightOf(value: number, unit: number, isTop: boolean): number {
  const gap = isTop ? 0 : 2;
  return Math.max(1.5, value * unit - gap);
}

/** One point over the middle of each bar, joined. */
export function linePath(
  values: readonly number[],
  center: (index: number) => number,
  heightAt: (value: number) => number,
): string {
  return values
    .map((value, index) => `${index === 0 ? "M" : "L"}${center(index)} ${heightAt(value)}`)
    .join("");
}

/** Something that can be opened: its row, and how far along that row it is. */
export interface Spot {
  row: number;
  at: number;
}

/** Where an arrow key goes from one spot: along its row, or to the closest in the next row that has any. */
export function spotAfter<Found extends Spot>(
  spots: readonly Found[],
  from: Spot,
  key: string,
): Found | undefined {
  const inRow = spots.filter(({ row }) => row === from.row);
  switch (key) {
    case "ArrowLeft":
      return inRow.findLast(({ at }) => at < from.at);
    case "ArrowRight":
      return inRow.find(({ at }) => at > from.at);
    case "ArrowUp":
      return closestIn(spots.findLast(({ row }) => row < from.row)?.row, spots, from.at);
    case "ArrowDown":
      return closestIn(spots.find(({ row }) => row > from.row)?.row, spots, from.at);
    default:
      return undefined;
  }
}

function closestIn<Found extends Spot>(
  row: number | undefined,
  spots: readonly Found[],
  at: number,
): Found | undefined {
  return spots
    .filter((spot) => spot.row === row)
    .toSorted((one, other) => Math.abs(one.at - at) - Math.abs(other.at - at))[0];
}
