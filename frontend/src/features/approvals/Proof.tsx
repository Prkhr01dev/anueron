import type { Schemas } from "../../api/client.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { MainVoiceStrip } from "../evidence/VoiceStrip.tsx";

interface ProofProps {
  /** Null for something that a person added. */
  evidence: Schemas["CheckedValue"] | null;
  name: string;
  callId: string;
  /** Underlined in the words. */
  value: Json;
  unit: string | null;
  lines: readonly Schemas["TranscriptLine"][] | undefined;
  plays: number;
}

/** The words behind the chosen line. Without any, it says why instead of showing an empty strip. */
export function Proof({ evidence, ...strip }: ProofProps) {
  const { noWords, noQuote } = strings.approvals;
  if (!evidence) return <p className="muted">{noWords}</p>;
  const { id, quotes, review_reason: reason } = evidence;
  if (quotes.length === 0) {
    return <p className="muted">{reason ? strings.evidence.reviewReasons[reason] : noQuote}</p>;
  }
  return <MainVoiceStrip key={id} valueId={id} quotes={quotes} {...strip} />;
}
