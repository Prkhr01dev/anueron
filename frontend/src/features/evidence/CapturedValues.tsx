import type { Schemas } from "../../api/client.ts";
import { EmptyState } from "../../components/EmptyState.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { humanise } from "../../format.ts";
import { isJsonObject, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { CallQuote } from "./CallQuote.tsx";
import { PlayClip } from "./PlayClip.tsx";

const { evidence } = strings;

const TONES: Record<Schemas["ValueStatus"], Tone> = {
  verified: "info",
  needs_review: "attention",
  not_stated: "neutral",
  refused: "neutral",
};

interface CapturedValuesProps {
  callId: string;
  values: Schemas["CheckedValue"][];
}

/** Each value with its status, exactly as the server gives it, and the words behind it. */
export function CapturedValues({ callId, values }: CapturedValuesProps) {
  if (values.length === 0) return <EmptyState text={evidence.empty} />;
  return (
    <ul className="rows">
      {values.map((captured) => (
        <li key={captured.id}>
          <Captured callId={callId} captured={captured} />
        </li>
      ))}
    </ul>
  );
}

function Captured({ callId, captured }: { callId: string; captured: Schemas["CheckedValue"] }) {
  const { id, field_key, item_index, status, review_reason, value, quotes } = captured;
  const label = humanise(field_key);
  const name = item_index > 0 ? evidence.valueNumber(label, item_index + 1) : label;
  return (
    <>
      <div className="split">
        <h3>{name}</h3>
        <Tag tone={TONES[status]} text={evidence.statuses[status]} />
      </div>
      {review_reason && <p>{evidence.reviewReasons[review_reason]}</p>}
      {value !== null && <JsonView name={field_key} value={readable(value as Json)} />}
      {quotes.map((quote) => (
        <CallQuote key={quote.utterance_id} callId={callId} quote={quote} />
      ))}
      {quotes.length > 0 && <PlayClip valueId={id} name={name} />}
    </>
  );
}

/** An item from the catalogue comes with its name, so its ID says nothing more. */
function readable(value: Json): Json {
  if (!isJsonObject(value)) return value;
  return Object.fromEntries(Object.entries(value).filter(([key]) => key !== "item_id"));
}
