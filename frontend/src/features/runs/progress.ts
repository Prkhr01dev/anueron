import type { Schemas } from "../../api/client.ts";
import { isLive } from "../calls/callState.ts";

/** How many people nobody has to wait for any more. */
export function doneIn(counts: readonly Schemas["PeopleInState"][]): number {
  return counts
    .filter(({ state }) => state && state !== "dial_unknown" && !isLive(state))
    .reduce((sum, { count }) => sum + count, 0);
}
