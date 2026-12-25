import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { strings } from "../../strings/index.ts";
import { CallQuote } from "../evidence/CallQuote.tsx";
import { PlayClip } from "../evidence/PlayClip.tsx";

type Finding = Schemas["Finding"];

const { today } = strings;

export function Findings({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) return <EmptyState text={today.noFindings} />;
  return (
    <ul className="rows">
      {findings.map((finding) => (
        <FindingRow key={finding.metric} finding={finding} />
      ))}
    </ul>
  );
}

function FindingRow({ finding }: { finding: Finding }) {
  const { answers, average, choices, playbook, question, sample_size } = finding;
  const isSummed = average !== null || choices !== null;
  return (
    <li>
      <div>
        <h3>{question}</h3>
        <p className="muted">{playbook}</p>
      </div>
      {average !== null && (
        <p className="average">
          {today.average} <strong>{average}</strong>
        </p>
      )}
      {choices && <Choices choices={choices} total={sample_size} />}
      {!isSummed && <p>{sample_size > 0 ? today.tooFew : today.noVerified}</p>}
      <CallLinks text={today.answerCalls(sample_size)} ids={finding.call_ids} />
      <CallLinks text={today.excluded(finding.excluded_count)} ids={finding.excluded_call_ids} />
      {isSummed && <h4>{today.newest}</h4>}
      <ul className="answers">
        {answers.map(({ value_id, call_id, value, quotes }) => (
          <li key={value_id}>
            <strong>{value}</strong>
            {quotes.map((quote) => (
              <CallQuote key={quote.utterance_id} callId={call_id} quote={quote} />
            ))}
            {quotes.length > 0 && <PlayClip valueId={value_id} name={`${question} ${value}`} />}
          </li>
        ))}
      </ul>
    </li>
  );
}

function Choices({ choices, total }: { choices: Schemas["ChoiceCount"][]; total: number }) {
  return (
    <ul className="choices">
      {choices.map(({ option, count, call_ids }) => (
        <li key={option}>
          <div className="split">
            <span>{option}</span>
            <strong>{today.answers(count)}</strong>
          </div>
          {/* Only repeats the number above. */}
          <progress value={count} max={total} aria-hidden="true" />
          <CallLinks text={today.answerCalls(count)} ids={call_ids} />
        </li>
      ))}
    </ul>
  );
}

/** The calls behind one number. Nothing when it is zero. */
function CallLinks({ text, ids }: { text: string; ids: string[] }) {
  if (ids.length === 0) return null;
  return (
    <details>
      <summary>{text}</summary>
      <ul className="call-links">
        {ids.map((id, index) => (
          <li key={id}>
            <Link className="text-link" href={href("/calls/:id", { id })}>
              {today.call(index + 1)}
            </Link>
          </li>
        ))}
      </ul>
    </details>
  );
}
