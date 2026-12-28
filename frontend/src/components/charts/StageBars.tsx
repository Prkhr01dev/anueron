import { Link } from "../../app/router.tsx";
import { ShareBar } from "./ShareBar.tsx";

export interface Stage {
  key: string;
  label: string;
  value: number;
  href: string;
  /** Of those that did not get here, how many still can. */
  waiting?: number;
  /** What became of the others. */
  note: string | null;
  /** Most were lost here. */
  isWorst: boolean;
}

interface StageBarsProps {
  label: string;
  stages: readonly Stage[];
}

/** How many are left at each step, from the first to the last. Each opens its records. */
export function StageBars({ label, stages }: StageBarsProps) {
  const most = stages[0]?.value ?? 0;
  return (
    <ol className="stages" aria-label={label}>
      {stages.map(({ key, label, value, href, waiting = 0, note, isWorst }) => (
        <li key={key}>
          <Link href={href}>
            <span className="stage-name">{label}</span>
            <strong>{value}</strong>
            <ShareBar
              whole={most}
              parts={[
                { look: "completed", count: value },
                { look: "waiting", count: waiting },
              ]}
            />
            {note && <span className={isWorst ? "stage-note worst" : "stage-note"}>{note}</span>}
          </Link>
        </li>
      ))}
    </ol>
  );
}
