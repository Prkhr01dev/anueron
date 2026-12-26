import type { Schemas } from "../../api/client.ts";

export type Audience = Schemas["Audience"];
export type Person = Pick<Schemas["PlannedPerson"], "id" | "name" | "phone_last4">;
export type Way = "everyone" | "filter" | "chosen";

export interface Filter {
  q: string;
  kind: Schemas["ContactKind"] | null;
}

/** What the server is asked for, or null while nothing is chosen. Empty never means everyone. */
export function audienceOf(way: Way, { q, kind }: Filter, chosen: readonly Person[]) {
  const nobody: Audience = { everyone: false, kind: null, q: null, contact_ids: [] };
  if (way === "everyone") return { ...nobody, everyone: true };
  if (way === "filter") return q || kind ? { ...nobody, q: q || null, kind } : null;
  // Sorted, so choosing the same people in another order is the same plan.
  return chosen.length ? { ...nobody, contact_ids: chosen.map(({ id }) => id).sort() } : null;
}

/** The new choice after ticks changed among the rows shown. People not shown stay chosen. */
export function choose(
  chosen: readonly Person[],
  shown: readonly Person[],
  ticked: ReadonlySet<string>,
): Person[] {
  const onScreen = new Set(shown.map(({ id }) => id));
  return [
    ...chosen.filter(({ id }) => !onScreen.has(id)),
    ...shown.filter(({ id }) => ticked.has(id)),
  ];
}
