import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Summary } from "./queries.ts";

const { today } = strings;

type Outcome = Schemas["CallOutcome"];

const MAIN = ["attempted", "completed", "ended_early", "not_reached"] as const;
const OTHERS = ["connected", "processing"] as const;

interface CallCountsProps {
  summary: Summary;
  playbook: string;
}

/** Each number opens the calls list with the filters it was counted with. */
export function CallCounts({ summary, playbook }: CallCountsProps) {
  const { calls: counts, date, status, updated_at } = summary;
  const linkTo = (outcome: Outcome) =>
    urlOf("/calls", { query: { date, playbook: playbook || null, outcome } });
  return (
    <>
      <ul className="figures">
        {MAIN.map((outcome) => (
          <li key={outcome}>
            <Link href={linkTo(outcome)}>
              <strong>{counts[outcome]}</strong>
              <span className="muted">{today.figures[outcome]}</span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="figures-note muted small">
        <Tag tone={status === "final" ? "neutral" : "info"} text={today.statuses[status]} />
        {OTHERS.map((outcome) => (
          <Link key={outcome} className="text-link" href={linkTo(outcome)}>
            {counts[outcome]} {today.figures[outcome]}
          </Link>
        ))}
        {updated_at && today.changed(formatDateTime(updated_at))}
      </p>
    </>
  );
}
