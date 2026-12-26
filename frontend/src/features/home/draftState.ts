import type { Schemas } from "../../api/client.ts";
import type { CardOf } from "./assistant.ts";

type Version = Schemas["VersionDetail"];

export type DraftState =
  /** Not saved yet. */
  | { name: "new" }
  /** Saved and still the newest version, so it can be published. */
  | { name: "saved"; version: Version }
  | { name: "published"; version: Version }
  /** The playbook has moved on, so this card is only history. */
  | { name: "changed" };

/** Read from the saved playbook, so a reload shows the same as the moment after the click. */
export function draftStateOf(
  card: Pick<CardOf<"playbook_draft">, "spec" | "based_on">,
  versions: readonly Version[] | undefined,
): DraftState {
  const [newest] = versions ?? [];
  if (!versions || !newest) return { name: "new" };
  const version = versions.find(({ spec }) => isSame(spec, card.spec));
  if (version?.published_at) return { name: "published", version };
  if (version === newest) return { name: "saved", version };
  const isUpToDate =
    card.based_on?.version === newest.version && card.based_on.revision === newest.revision;
  return { name: isUpToDate ? "new" : "changed" };
}

/** Equal whatever the order of their keys: the database does not keep it. */
export function isSame(one: unknown, other: unknown): boolean {
  if (typeof one !== "object" || typeof other !== "object" || !one || !other) return one === other;
  if (Array.isArray(one) !== Array.isArray(other)) return false;
  const left = new Map<string, unknown>(Object.entries(one));
  const right = new Map<string, unknown>(Object.entries(other));
  return (
    left.size === right.size &&
    [...left].every(([key, value]) => right.has(key) && isSame(value, right.get(key)))
  );
}
