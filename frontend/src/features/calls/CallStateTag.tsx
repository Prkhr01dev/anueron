import type { Schemas } from "../../api/client.ts";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

type State = Schemas["CallState"];

const TONES: Record<State, Tone> = {
  queued: "info",
  cancelled: "neutral",
  dialing: "info",
  dial_unknown: "attention",
  in_progress: "info",
  processing: "info",
  completed: "neutral",
  ended_early: "neutral",
  not_reached: "neutral",
};

export function CallStateTag({ state }: { state: State }) {
  return <Tag tone={TONES[state]} text={strings.calls.states[state]} />;
}
