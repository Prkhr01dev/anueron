import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";
import { isLive } from "../calls/callState.ts";

/** How many people nobody has to wait for any more. */
export function doneIn(counts: readonly Schemas["PeopleInState"][]): number {
  return counts
    .filter(({ state }) => state && state !== "dial_unknown" && !isLive(state))
    .reduce((sum, { count }) => sum + count, 0);
}

/** "3 completed, 2 not reached": what came of the calls that are over. */
export function resultOf(counts: readonly Schemas["PeopleInState"][]): string {
  return counts
    .filter(({ state }) => state && !isLive(state))
    .map(({ state, count }) => `${count} ${state ? strings.calls.states[state].toLowerCase() : ""}`)
    .join(", ");
}
