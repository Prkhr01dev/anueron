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

/** Of a person in a run, who may not have been called yet. */
export function PersonStateTag({ state }: Pick<Schemas["PeopleInState"], "state">) {
  return state ? <CallStateTag state={state} /> : <Tag text={strings.runs.run.notCalled} />;
}
