import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { strings } from "../../strings/index.ts";
import { ClipPlayer } from "../evidence/Clip.tsx";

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
  const [first, ...others] = isSummed ? answers : [];
  return (
    <li>
      <div className="finding-head">
        <div>
          <h3>{question}</h3>
          <p className="muted small">{playbook}</p>
        </div>
        {average !== null && (
          <p className="average">
            <span className="muted small">{today.average}</span> <strong>{average}</strong>
          </p>
        )}
      </div>
      {choices && <Choices choices={choices} total={sample_size} />}
      {!isSummed && <p>{sample_size > 0 ? today.tooFew : today.noVerified}</p>}
      {!isSummed && <Answers question={question} answers={answers} />}
      {first && <Answers question={question} answers={[first]} />}
      <div className="finding-more">
        {others.length > 0 && (
          <details>
            <summary>{today.moreAnswers(others.length)}</summary>
            <Answers question={question} answers={others} />
          </details>
        )}
        <CallLinks text={today.answerCalls(sample_size)} ids={finding.call_ids} />
        <CallLinks text={today.excluded(finding.excluded_count)} ids={finding.excluded_call_ids} />
      </div>
    </li>
  );
}

function Answers({ question, answers }: { question: string; answers: Schemas["Answer"][] }) {
  return (
    <ul className="answers">
      {answers.map(({ value_id, call_id, value, quotes }) => (
        <li key={value_id}>
          <strong>{value}</strong>
          {quotes.length > 0 && (
            <ClipPlayer
              valueId={value_id}
              name={`${question} ${value}`}
              callId={call_id}
              quotes={quotes}
            />
          )}
        </li>
      ))}
    </ul>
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
