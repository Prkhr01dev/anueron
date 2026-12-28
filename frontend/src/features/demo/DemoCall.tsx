import { useId } from "react";
import type { Schemas } from "../../api/client.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDate, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { ProposalStatusTag } from "../approvals/ProposalStatusTag.tsx";
import { StatusTag } from "../evidence/CapturedValues.tsx";
import { useDemoClip } from "../evidence/useClip.ts";
import { Quotes, Strip, useWasPlayed } from "../evidence/VoiceStrip.tsx";
import { answerTo, byQuestion, spokenPart, summaryOf } from "./words.ts";

const { demo } = strings;

type Value = Schemas["DemoValue"];

/** One call: what was understood, the words behind it, and what a person decides. */
export function DemoCall({ call }: { call: Schemas["DemoCallDetail"] }) {
  const { playbook, day, outcome, values, requests } = call;
  // Only this one loads its wave at once. The server allows few clips in a minute.
  const first = values.find((value) => value.has_clip);
  return (
    <article className="demo-call">
      <header>
        <h2>{summaryOf(call)}</h2>
        <p className="muted small">
          <PlainText text={playbook} />,{" "}
          {demo.heading(formatDate(day), strings.calls.outcomes[outcome])}
        </p>
      </header>
      {values.length > 0 && (
        <ul className="rows">
          {byQuestion(values).map(({ id, question, values: answers }) => (
            <li key={id}>
              <h3>
                <PlainText text={question} />
              </h3>
              {answers.map((value, index) => (
                <Answer
                  key={value.id}
                  value={value}
                  name={index > 0 ? strings.evidence.valueNumber(question, index + 1) : question}
                  isFirst={value === first}
                />
              ))}
            </li>
          ))}
        </ul>
      )}
      <Decision requests={requests} />
    </article>
  );
}

interface AnswerProps {
  value: Value;
  name: string;
  isFirst: boolean;
}

function Answer({ value, name, isFirst }: AnswerProps) {
  const { text, isKnown } = answerTo(value);
  return (
    <>
      <div className="split">
        <p className={isKnown ? "demo-answer" : "muted"}>
          <PlainText text={text} />
        </p>
        <StatusTag status={value.status} />
      </div>
      {value.has_clip ? (
        <DemoStrip value={value} name={name} isFirst={isFirst} />
      ) : (
        value.quotes.length > 0 && (
          <div className="strip silent">
            <div className="strip-main">
              <Quotes quotes={value.quotes} {...spokenPart(value)} />
              <p className="silent-note">{demo.silent}</p>
            </div>
          </div>
        )
      )}
    </>
  );
}

function DemoStrip({ value, name, isFirst }: AnswerProps) {
  const { clip, wasPlayed } = useWasPlayed(useDemoClip(value.id));
  return (
    <Strip
      name={name}
      clip={clip}
      loadsWave={isFirst || wasPlayed}
      quotes={value.quotes}
      {...spokenPart(value)}
    />
  );
}

/** What waits for a person. A visitor gets no button for it, not even one that does nothing. */
function Decision({ requests }: { requests: readonly Schemas["DemoRequest"][] }) {
  const id = useId();
  return (
    <section className="demo-decision" aria-labelledby={id}>
      <h2 id={id}>{demo.decision}</h2>
      {requests.map(({ action, status }, index) => (
        <div
          key={index}
          className={status === "approved" || status === "declined" ? "callout decided" : "callout"}
        >
          <strong>{humanise(action)}</strong>
          <ProposalStatusTag status={status} />
          <p>{demo.decisions[status]}</p>
        </div>
      ))}
      {requests.length > 0 ? (
        <p className="muted small">{demo.inTheApp}</p>
      ) : (
        <p className="muted">{demo.nothingToDecide}</p>
      )}
      <div className="actions">
        <a className="text-link" href={demo.landing}>
          {demo.about}
        </a>
      </div>
    </section>
  );
}
