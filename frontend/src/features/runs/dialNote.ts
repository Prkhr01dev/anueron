import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

type Preview = Pick<Schemas["RunPreview"], "why_not" | "calls_are_off">;

/** Why no phone rings, and what happens instead. Null when phones are dialled. */
export function dialNote({ why_not, calls_are_off }: Preview): string | null {
  if (!why_not) return null;
  // Then the browser calls no one either, so there is nothing instead.
  return calls_are_off ? why_not : strings.runs.review.cannotDial(why_not);
}
