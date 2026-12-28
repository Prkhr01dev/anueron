import type { Schemas } from "../../api/client.ts";

type Request = Pick<Schemas["ProposalSummary"], "id">;

/**
 * What a person has seen of the requests, kept on this device. Only IDs, which say nothing about
 * anyone. IDs are time-ordered, so one of them stands for everything before it.
 */
export interface Seen {
  upTo: string;
  /** Newer ones that were opened one by one. */
  also: readonly string[];
}

const NOTHING: Seen = { upTo: "", also: [] };

export function readSeen(saved: string | null): Seen {
  try {
    const value: unknown = JSON.parse(saved ?? "null");
    if (typeof value !== "object" || value === null) return NOTHING;
    const { upTo, also } = value as Partial<Record<keyof Seen, unknown>>;
    if (typeof upTo !== "string" || !Array.isArray(also)) return NOTHING;
    return { upTo, also: also.filter((id) => typeof id === "string") };
  } catch {
    return NOTHING;
  }
}

export function unseenOf<Row extends Request>(rows: readonly Row[], { upTo, also }: Seen): Row[] {
  return rows.filter(({ id }) => id > upTo && !also.includes(id));
}

/** "13", or "20+" when all that were read are new and there are more. Empty when none is. */
export function countNew(
  { items, next_before }: { items: readonly Request[]; next_before: string | null },
  seen: Seen,
): string {
  const { length } = unseenOf(items, seen);
  if (length === 0) return "";
  return length === items.length && next_before ? `${length}+` : String(length);
}

export function seeAll(rows: readonly Request[], seen: Seen): Seen {
  return { upTo: newestOf(rows, seen.upTo), also: [] };
}

/** The others stay unseen, also older ones. */
export function seeOne(id: string, seen: Seen): Seen {
  return unseenOf([{ id }], seen).length > 0 ? { ...seen, also: [...seen.also, id] } : seen;
}

/** The latest of these and of what was known before, which may have been decided meanwhile. */
export function newestOf(rows: readonly Request[], known = ""): string {
  return rows.reduce((latest, { id }) => (id > latest ? id : latest), known);
}

/** What came after the newest one known. Null means the page has only opened, so nothing did. */
export function arrivedSince<Row extends Request>(
  rows: readonly Row[],
  known: string | null,
): Row[] {
  return known === null ? [] : rows.filter(({ id }) => id > known);
}
