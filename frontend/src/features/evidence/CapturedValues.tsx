import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { humanise } from "../../format.ts";
import { isJsonObject, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { ClipButton } from "./ClipButton.tsx";
import { linkTo } from "./links.ts";
import { VoiceStrip } from "./VoiceStrip.tsx";

const { evidence } = strings;

type Value = Schemas["CheckedValue"];

interface CapturedProps {
  callId: string;
  values: Value[];
}

const TONES: Record<Schemas["ValueStatus"], Tone> = {
  verified: "good",
  needs_review: "attention",
  not_stated: "neutral",
  refused: "attention",
};

/** Beside the conversation: a button plays the words, and a link goes to their line. */
export function CapturedValues({ callId, values }: CapturedProps) {
  if (values.length === 0) return <EmptyState text={evidence.empty} />;
  return (
    <ul className="items">
      {values.map((captured) => {
        const [quote] = captured.quotes;
        return (
          <li key={captured.id} className="item captured">
            <div className="item-main">
              <h3>{nameOf(captured)}</h3>
              <Answer captured={captured} />
              {quote && (
                <Link className="text-link small" href={linkTo(callId, quote)}>
                  {evidence.goToLine}
                </Link>
              )}
            </div>
            <StatusTag status={captured.status} />
            {quote && <ClipButton valueId={captured.id} name={nameOf(captured)} />}
          </li>
        );
      })}
    </ul>
  );
}

/** On its own: each value with the words behind it. */
export function Evidence({ callId, values }: CapturedProps) {
  if (values.length === 0) return <EmptyState text={evidence.empty} />;
  return (
    <ul className="rows">
      {values.map((captured) => (
        <li key={captured.id}>
          <div className="split">
            <div className="item-main">
              <h4>{nameOf(captured)}</h4>
              <Answer captured={captured} />
            </div>
            <StatusTag status={captured.status} />
          </div>
          {captured.quotes.length > 0 && (
            <VoiceStrip
              valueId={captured.id}
              name={nameOf(captured)}
              callId={callId}
              quotes={captured.quotes}
            />
          )}
        </li>
      ))}
    </ul>
  );
}

function Answer({ captured: { field_key, review_reason, value } }: { captured: Value }) {
  return (
    <>
      {value !== null && <JsonView name={field_key} value={readable(value as Json)} />}
      {review_reason && <p className="muted small">{evidence.reviewReasons[review_reason]}</p>}
    </>
  );
}

export function StatusTag({ status }: { status: Value["status"] }) {
  return (
    <Tag
      tone={TONES[status]}
      text={evidence.statuses[status]}
      {...(status === "refused" && { icon: "refused" })}
    />
  );
}

function nameOf({ field_key, item_index }: Value): string {
  const label = humanise(field_key);
  return item_index > 0 ? evidence.valueNumber(label, item_index + 1) : label;
}

/** An item from the catalogue comes with its name. Its ID and unit factor are for the server. */
function readable(value: Json): Json {
  if (!isJsonObject(value)) return value;
  return Object.fromEntries(
    Object.entries(value).filter(([key]) => !["item_id", "factor"].includes(key)),
  );
}
