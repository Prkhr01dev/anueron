import type { Schemas } from "../../api/client.ts";
import { isLive } from "../calls/callState.ts";

type Counts = readonly Schemas["PeopleInState"][];
type State = Schemas["PeopleInState"]["state"];

/** How many people nobody has to wait for any more. */
export function doneIn(counts: Counts): number {
  return counts
    .filter(({ state }) => state && state !== "dial_unknown" && !isLive(state))
    .reduce((sum, { count }) => sum + count, 0);
}

/** In the order of the bar, with the look of each on the dashboard. */
const LOOKS = [
  ["completed", "completed"],
  ["ended_early", "ended_early"],
  ["not_reached", "not_reached"],
  ["processing", "processing"],
  ["in_progress", "processing"],
  ["dialing", "processing"],
  ["queued", "processing"],
  ["dial_unknown", "unclear"],
  ["cancelled", "cancelled"],
  [null, "rest"],
] as const satisfies readonly (readonly [State, string])[];

/** Less than this, in hundredths of the bar, cannot be seen. */
const LEAST = 1.5;

export interface RunPart {
  state: State;
  look: string;
  count: number;
  /** In hundredths of the bar. */
  start: number;
  width: number;
}

/** What became of everyone in a run. Together the parts are all of its people. */
export function partsOf(counts: Counts): RunPart[] {
  const found = LOOKS.flatMap(([state, look]) => {
    const count = counts.find((each) => each.state === state)?.count ?? 0;
    return count > 0 ? [{ state, look, count }] : [];
  });
  const all = found.reduce((sum, { count }) => sum + count, 0);
  const spare = 100 - LEAST * found.length;
  let start = 0;
  return found.map((part) => {
    const width = LEAST + (part.count / all) * spare;
    const placed = { ...part, start, width };
    start += width;
    return placed;
  });
}
