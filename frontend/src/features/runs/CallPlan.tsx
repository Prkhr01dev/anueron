import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { Facts } from "../../components/Facts.tsx";
import { Notice } from "../../components/Notice.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { describe } from "../contacts/describe.ts";
import type { Audience } from "./audience.ts";
import { dialNote } from "./dialNote.ts";
import { LaunchDialog } from "./LaunchDialog.tsx";
import { previewQuery } from "./queries.ts";
import { useSettled } from "./useSettled.ts";

const { review } = strings.runs;

interface CallPlanProps {
  playbookId: string;
  audience: Audience;
  /** Said after the AI and recording notice. "" for none. */
  message: string;
}

/**
 * Who would be called, who is left out and why, and the highest cost, as the server works it out.
 * Launching needs a person: it opens a dialog that sends exactly what was on the screen.
 */
export function CallPlan({ playbookId, audience, message }: CallPlanProps) {
  const settled = useSettled(message.trim());
  const plan = { playbook_id: playbookId, audience, message: settled || null };
  const query = useQuery({ ...previewQuery(plan), placeholderData: keepPreviousData });
  const [launching, setLaunching] = useState<Schemas["NewRun"] | null>(null);
  const [launched, setLaunched] = useState<Schemas["RunPreview"] | null>(null);
  const isCurrent = settled === message.trim() && !query.isPlaceholderData && !query.isFetching;
  return (
    <QueryView query={query}>
      {(preview) => (
        <div className="stack" aria-busy={!isCurrent}>
          <Review preview={preview} />
          {preview.eligible.count === 0 ? (
            <Notice>{review.nobody}</Notice>
          ) : (
            !preview.is_over_cap &&
            !preview.calls_are_off && (
              <Button
                look="dark"
                isBusy={!isCurrent}
                onClick={() => {
                  setLaunching({ ...plan, seen: preview.seen, is_not_advertising: true });
                  setLaunched(preview);
                }}
              >
                {preview.can_dial
                  ? review.launch(preview.eligible.count)
                  : review.launchBrowser(preview.eligible.count)}
              </Button>
            )
          )}
          {launching && launched && (
            <LaunchDialog run={launching} preview={launched} onClose={() => setLaunching(null)} />
          )}
        </div>
      )}
    </QueryView>
  );
}

function Review({ preview }: { preview: Schemas["RunPreview"] }) {
  const { eligible, excluded } = preview;
  const note = dialNote(preview);
  const leftOut = excluded.reduce((sum, { count }) => sum + count, 0);
  return (
    <>
      <Facts
        facts={{
          [review.called]: <span className="figure">{eligible.count}</span>,
          [review.leftOut]: <span className="figure">{leftOut}</span>,
          [review.cost]: <span className="figure">{formatPaise(preview.highest_cost_paise)}</span>,
          [review.version]: <span className="figure">{preview.playbook_version}</span>,
        }}
      />
      <p className="muted small">{review.costNote}</p>
      {preview.is_over_cap && <Notice tone="danger">{review.overCap}</Notice>}
      {note && <Notice>{note}</Notice>}
      <div>
        <h3>{review.opening}</h3>
        <p className="message">{preview.spoken_opening}</p>
      </div>
      <PeopleList title={review.called} {...eligible} />
      {excluded.map(({ reason, ...people }) => (
        <PeopleList key={reason} title={review.exclusions[reason]} {...people} />
      ))}
    </>
  );
}

function PeopleList({ title, count, items }: Schemas["People"] & { title: string }) {
  if (count === 0) return null;
  return (
    <details className="people-list">
      <summary>
        {title}
        <span className="muted">{count}</span>
      </summary>
      <ul className="lines">
        {items.map((person) => (
          <li key={person.id}>{describe(person)}</li>
        ))}
      </ul>
      {items.length < count && <p className="muted small">{review.first(items.length, count)}</p>}
    </details>
  );
}
