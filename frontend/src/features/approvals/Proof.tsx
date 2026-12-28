import type { Schemas } from "../../api/client.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { MainVoiceStrip } from "../evidence/VoiceStrip.tsx";

interface ProofProps {
  /** Null for something that a person added. */
  evidence: Schemas["CheckedValue"] | null;
  name: string;
  /** It is about the one answer that is saved, not about a line of several. */
  isAnswer?: boolean;
  callId: string;
  /** Underlined in the words. */
  value: Json;
  unit: string | null;
  lines: readonly Schemas["TranscriptLine"][] | undefined;
  plays: number;
}

/** The words behind the chosen line. Without any, the strip says so, and why. */
export function Proof({ evidence, isAnswer = false, ...strip }: ProofProps) {
  const { noWords, noQuote } = strings.approvals;
  if (evidence && evidence.quotes.length > 0) {
    const { id, quotes } = evidence;
    return <MainVoiceStrip key={id} valueId={id} quotes={quotes} {...strip} />;
  }
  const reason = evidence?.review_reason;
  return (
    <>
      <p className="strip silent">{isAnswer ? noQuote : noWords}</p>
      {reason && <p className="muted">{strings.evidence.reviewReasons[reason]}</p>}
    </>
  );
}
