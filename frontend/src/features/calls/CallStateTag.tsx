import type { Schemas } from "../../api/client.ts";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

type State = Schemas["CallState"];

const TONES: Record<State, Tone> = {
  queued: "neutral",
  cancelled: "neutral",
  dialing: "info",
  dial_unknown: "danger",
  in_progress: "info",
  processing: "info",
  completed: "good",
  ended_early: "neutral",
  not_reached: "danger",
};

export function CallStateTag({ state }: { state: State }) {
  return (
    <Tag
      tone={TONES[state]}
      text={strings.calls.states[state]}
      {...(state === "ended_early" && { icon: "clock" })}
    />
  );
}
