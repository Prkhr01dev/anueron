import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";

/** Opens the call at the line in which this was said. */
export function linkTo(callId: string, { utterance_id }: Schemas["Quote"]): string {
  return `${href("/calls/:id", { id: callId })}?line=${utterance_id}`;
}
