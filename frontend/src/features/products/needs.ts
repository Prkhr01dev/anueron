const SHOWN = 4;
/** What has none left never takes the whole place while something else runs out. */
const LEAST_EMPTY = 2;

/** How many of each kind fit above the list, out of stock first. */
export function sharesOf(empty: number, soon: number): { empty: number; soon: number } {
  const first = Math.min(empty, Math.max(LEAST_EMPTY, SHOWN - soon));
  return { empty: first, soon: Math.min(soon, SHOWN - first) };
}
