import type { ReactNode, Ref } from "react";
import type { Schemas } from "../../api/client.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDate, formatShortDay, humanise } from "../../format.ts";
import { isDay, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { amountText, type AmountKey } from "./lines.ts";
import { payloadOf } from "./payload.ts";
import type { NamedLine } from "./useNamedLines.ts";

const text = strings.approvals.sentence;
/** More than this and the lines below say it better. */
const MOST_ITEMS = 3;

interface SentenceProps {
  heading: Ref<HTMLHeadingElement>;
  proposal: Schemas["ProposalDetail"];
  /** Null for an action that is not about products. */
  lines: readonly NamedLine[] | null;
  amountKey: AmountKey;
  /** Plays the words behind a line. */
  onHear: (line: number) => void;
}

/** What the request says, in one sentence. A line under its words means that they can be heard. */
export function Sentence({ heading, proposal, lines, amountKey, onHear }: SentenceProps) {
  const who = <PlainText text={proposal.contact_name} />;
  return (
    <h2 ref={heading} className="sentence" tabIndex={-1}>
      {lines ? (
        <>
          {who}
          {amountKey === "change" ? text.reportsChange : text.asksFor}
          {lines.length > MOST_ITEMS ? (
            text.items(lines.length)
          ) : (
            <Items lines={lines} amountKey={amountKey} onHear={onHear} />
          )}
          {neededBy(proposal.values)}
        </>
      ) : (
        <Other proposal={proposal} who={who} onHear={() => onHear(0)} />
      )}
    </h2>
  );
}

interface ItemsProps {
  lines: readonly NamedLine[];
  amountKey: AmountKey;
  onHear: (line: number) => void;
}

function Items({ lines, amountKey, onHear }: ItemsProps) {
  if (lines.length === 0) return text.nothingSold;
  return lines.map(({ amount, unit, name }, index) => (
    <span key={index}>
      {index > 0 && (index === lines.length - 1 ? text.and : ", ")}
      <Heard isDoubt={amount === null} onHear={() => onHear(index)}>
        {amountText(amount, unit, amountKey) ?? text.unclearAmount}
      </Heard>
      {text.of}
      {name ?? text.unclearItem}
    </span>
  ));
}

interface OtherProps {
  proposal: Schemas["ProposalDetail"];
  who: ReactNode;
  onHear: () => void;
}

/** Actions without lines. One that has no sentence of its own is still named. */
function Other({ proposal, who, onHear }: OtherProps) {
  const { comment = null, callback_on: day = null } = payloadOf(proposal);
  if (typeof comment === "string") {
    return (
      <>
        {who}
        {text.said}
        <Heard onHear={onHear}>
          <PlainText text={comment} />
        </Heard>
      </>
    );
  }
  if (isDay(day)) {
    return (
      <>
        {who}
        {text.callBack}
        <Heard onHear={onHear}>{formatDate(day)}</Heard>
      </>
    );
  }
  return (
    <>
      {text.other(humanise(proposal.action))}
      {who}
    </>
  );
}

interface HeardProps {
  isDoubt?: boolean;
  onHear: () => void;
  children: ReactNode;
}

function Heard({ isDoubt = false, onHear, children }: HeardProps) {
  return (
    <button type="button" className={isDoubt ? "heard doubt" : "heard"} onClick={onHear}>
      {children}
    </button>
  );
}

/** " by 27 Dec", from the one checked day of the call, or the one under a key such as needed_by. */
function neededBy(values: readonly Schemas["CheckedValue"][]): string {
  const days = values.filter(({ status, value }) => status === "verified" && isDay(value as Json));
  const named = days.find(({ field_key }) => field_key.endsWith("_by"));
  const day = (named ?? (days.length === 1 ? days[0] : undefined))?.value as Json | undefined;
  return typeof day === "string" ? text.by(formatShortDay(day)) : "";
}
