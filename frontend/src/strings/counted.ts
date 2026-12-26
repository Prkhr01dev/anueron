/** "1 call", "3 calls" */
export function counted(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** Units are the business's own words. Only those that surely are English nouns change. */
const PLURALS: Partial<Record<string, string>> = {
  bag: "bags",
  bottle: "bottles",
  box: "boxes",
  can: "cans",
  carton: "cartons",
  case: "cases",
  crate: "crates",
  jar: "jars",
  pack: "packs",
  packet: "packets",
  pair: "pairs",
  piece: "pieces",
  pouch: "pouches",
  roll: "rolls",
  sack: "sacks",
  set: "sets",
  tin: "tins",
  tube: "tubes",
  unit: "units",
};

/** "bottles" for 3 of them, and "kg" whatever the number is. */
export function unitOf(quantity: number, unit: string): string {
  return quantity === 1 ? unit : (PLURALS[unit] ?? unit);
}
