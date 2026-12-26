import { useState, type ReactNode } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Meter } from "../../components/charts/PathChart.tsx";
import { strings } from "../../strings/index.ts";
import { ClipButton } from "../evidence/ClipButton.tsx";
import { linkTo } from "../evidence/links.ts";

type Finding = Schemas["Finding"];
type Answer = Schemas["Answer"];

const { dashboard } = strings;
const { wants } = dashboard;
/** As many as stand beside the products without making the section longer. */
const SHOWN = 2;

/** The answers to the playbooks' questions, those with the most answers first. */
export function Findings({ findings }: { findings: readonly Finding[] }) {
  const [showsAll, setShowsAll] = useState(false);
  return (
    <>
      <ul className="findings">
        {findings.slice(0, showsAll ? undefined : SHOWN).map((finding) => (
          <li key={finding.metric}>
            <FindingView finding={finding} />
          </li>
        ))}
      </ul>
      {findings.length > SHOWN && (
        <Button aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
          {showsAll ? dashboard.showFewer : dashboard.showAll(findings.length)}
        </Button>
      )}
    </>
  );
}

function FindingView({ finding }: { finding: Finding }) {
  const { answers, average, choices, playbook, question, sample_size } = finding;
  const isSummed = average !== null || choices !== null;
  const quoted = isSummed ? answers.filter(({ quotes }) => quotes.length > 0) : answers;
  const [first, ...others] = quoted;
  return (
    <>
      <h3>{question}</h3>
      <p className="faint small">{wants.answersOf(playbook, sample_size)}</p>
      {average !== null && (
        <p>
          <span className="dash-figure">{average}</span>{" "}
          <span className="muted">{wants.average}</span>
        </p>
      )}
      {choices && (
        <ul className="finding-choices">
          {choices.map(({ option, count, call_ids }) => (
            <li key={option}>
              <Calls
                ids={call_ids}
                summary={
                  <>
                    <span className="small">{option}</span>
                    <Meter value={count} outOf={sample_size} />
                    <span>{count}</span>
                  </>
                }
              />
            </li>
          ))}
        </ul>
      )}
      {!isSummed && sample_size > 0 && <p className="muted small">{wants.tooFew}</p>}
      {first && <Said question={question} answer={first} />}
      {others.length > 0 && (
        <details>
          <summary>{wants.more(others.length)}</summary>
          {others.map((answer) => (
            <Said key={answer.value_id} question={question} answer={answer} />
          ))}
        </details>
      )}
      {average !== null && <Calls ids={finding.call_ids} summary={wants.counted} />}
      <Calls
        ids={finding.excluded_call_ids}
        summary={finding.excluded_count > 0 && wants.excluded(finding.excluded_count)}
      />
    </>
  );
}

/** One answer with the words behind it. */
function Said({ question, answer }: { question: string; answer: Answer }) {
  const { value_id, call_id, value, quotes } = answer;
  const quote = quotes.at(-1);
  return (
    <div className="finding-said">
      {quote && <ClipButton valueId={value_id} name={`${question} ${value}`} />}
      <p>
        <strong>{value}</strong> {quote && <q>{quote.text}</q>}{" "}
        <Link
          className="text-link small"
          href={quote ? linkTo(call_id, quote) : href("/calls/:id", { id: call_id })}
        >
          {wants.inCall}
        </Link>
      </p>
    </div>
  );
}

/** A number that opens the calls behind it. The list of calls cannot be asked for these. */
function Calls({ ids, summary }: { ids: readonly string[]; summary: ReactNode }) {
  if (!summary) return null;
  if (ids.length === 0) return <div className="finding-row">{summary}</div>;
  return (
    <details className="finding-calls">
      <summary className="finding-row">{summary}</summary>
      <ul>
        {ids.map((id, index) => (
          <li key={id}>
            <Link className="text-link small" href={href("/calls/:id", { id })}>
              {wants.call(index + 1)}
            </Link>
          </li>
        ))}
      </ul>
    </details>
  );
}
