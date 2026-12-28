interface Counted {
  unit: string;
  available: number;
}

/**
 * The largest quantity of each unit, for a bar beside the others. Pieces and metres have no common
 * scale, and one product alone has none either.
 */
export function largestByUnit(products: readonly Counted[]): ReadonlyMap<string, number> {
  const all = new Map<string, number[]>();
  for (const { unit, available } of products) {
    all.set(unit, [...(all.get(unit) ?? []), available]);
  }
  return new Map(
    [...all].flatMap(([unit, amounts]) => {
      const largest = Math.max(...amounts);
      return amounts.length > 1 && largest > 0 ? [[unit, largest] as const] : [];
    }),
  );
}
