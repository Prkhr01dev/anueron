import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { formatDate, humanise } from "../../format.ts";
import { isDay, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { ClipButton } from "./ClipButton.tsx";
import { itemWords } from "./item.ts";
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

/** An item or a day in one line. Any other value stands under what it is called. */
function Answer({ captured }: { captured: Value }) {
  const { field_key, review_reason } = captured;
  const value = captured.value as Json;
  const item = itemWords(value);
  return (
    <>
      {item || isDay(value) ? (
        <p>
          <PlainText text={nameOf(captured)} />
        </p>
      ) : (
        <>
          <p className="captured-label">{labelOf(captured)}</p>
          {value !== null && <JsonView name={field_key} value={value} />}
        </>
      )}
      {item?.heard && (
        <p className="muted small">
          {evidence.item.heardAs}
          <PlainText text={evidence.item.quoted(item.heard)} />
        </p>
      )}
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

function labelOf({ field_key, item_index }: Value): string {
  const label = humanise(field_key);
  return item_index > 0 ? evidence.valueNumber(label, item_index + 1) : label;
}

/** What it says, where one line can, or else what it is called. */
function nameOf(captured: Value): string {
  const value = captured.value as Json;
  const label = labelOf(captured);
  return itemWords(value)?.title ?? (isDay(value) ? `${label} ${formatDate(value)}` : label);
}
