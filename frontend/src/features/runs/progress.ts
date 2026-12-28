import type { Schemas } from "../../api/client.ts";
import { isLive } from "../calls/callState.ts";

type Counts = readonly Schemas["PeopleInState"][];
type State = Schemas["PeopleInState"]["state"];

/** How many people nobody has to wait for any more. */
export function doneIn(counts: Counts): number {
  return countOf(counts, (state) => state !== null && state !== "dial_unknown" && !isLive(state));
}

const REACHED: ReadonlySet<State> = new Set([
  "in_progress",
  "processing",
  "completed",
  "ended_early",
]);

/** People who picked up. */
export function reachedIn(counts: Counts): number {
  return countOf(counts, (state) => REACHED.has(state));
}

/** People who can be tried again in another round. A person whose result is unknown is not one. */
export function notReachedIn(counts: Counts): number {
  return countOf(counts, isNotReached);
}

/** People whose phone may have rung. Nobody knows, so nothing is planned for them. */
export function unknownIn(counts: Counts): number {
  return countOf(counts, (state) => state === "dial_unknown");
}

export function isNotReached(state: State): boolean {
  return state === "not_reached";
}

function countOf(counts: Counts, isMeant: (state: State) => boolean): number {
  return counts.filter(({ state }) => isMeant(state)).reduce((sum, { count }) => sum + count, 0);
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
