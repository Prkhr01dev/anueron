import type { Schemas } from "../../api/client.ts";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { CallStateTag } from "../calls/CallStateTag.tsx";

const TONES: Record<Schemas["RunState"], Tone> = {
  live: "info",
  finished: "good",
  stopped: "neutral",
};

export function RunStateTag({ state }: { state: Schemas["RunState"] }) {
  return <Tag tone={TONES[state]} text={strings.runs.states[state]} />;
}

type PersonState = Schemas["PeopleInState"]["state"];

/** Whoever was not called yet still waits for it, until the run is over. */
export function nameOfState(state: PersonState, run: Schemas["RunState"]): string {
  if (state) return strings.calls.states[state];
  return run === "live" ? strings.runs.waiting : strings.runs.run.notCalled;
}

export function PersonStateTag({ state, run }: { state: PersonState; run: Schemas["RunState"] }) {
  return state ? <CallStateTag state={state} /> : <Tag text={nameOfState(state, run)} />;
}
