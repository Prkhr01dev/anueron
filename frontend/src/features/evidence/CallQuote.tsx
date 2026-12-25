import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { strings } from "../../strings/index.ts";

/** Words from a call, with a link that opens the call at that line. */
export function CallQuote({ callId, quote }: { callId: string; quote: Schemas["Quote"] }) {
  const { utterance_id, speaker, text } = quote;
  return (
    <blockquote>
      <p>
        <span className="muted">{strings.calls.speakers[speaker]}: </span>
        {text}
      </p>
      <Link
        className="text-link"
        href={`${href("/calls/:id", { id: callId })}?line=${utterance_id}`}
      >
        {strings.evidence.hearLine}
      </Link>
    </blockquote>
  );
}
