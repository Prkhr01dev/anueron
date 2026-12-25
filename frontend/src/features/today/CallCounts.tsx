import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { strings } from "../../strings/index.ts";

const OUTCOMES = [
  "attempted",
  "connected",
  "completed",
  "ended_early",
  "not_reached",
  "processing",
] as const satisfies readonly Schemas["CallOutcome"][];

interface CallCountsProps {
  counts: Schemas["CallCounts"];
  date: string;
  playbook: string;
}

/** Each number opens the calls list with the filters it was counted with. */
export function CallCounts({ counts, date, playbook }: CallCountsProps) {
  return (
    <>
      <ul className="counts">
        {OUTCOMES.map((outcome) => (
          <li key={outcome}>
            <Link
              className="count"
              href={urlOf("/calls", { query: { date, playbook: playbook || null, outcome } })}
            >
              <strong>{counts[outcome]}</strong>
              <span>{strings.calls.outcomes[outcome]}</span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="muted">{strings.today.callsHint}</p>
    </>
  );
}
