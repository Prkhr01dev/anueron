import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Button } from "../../components/Button.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { explainReason } from "../notifications/reason.ts";
import { WaitingLine } from "./WaitingLine.tsx";

const { evidence, notifications, today } = strings;
const SHOWN = 4;

/** Whatever else a person should look at: failed calls and messages, and unclear details. */
export function Problems({ waiting }: { waiting: Schemas["Waiting"] }) {
  const [showsAll, setShowsAll] = useState(false);
  const lines = [
    ...waiting.calls.map(({ call_id, started_at, failed_job }) => (
      <WaitingLine
        key={call_id}
        to={href("/calls/:id", { id: call_id })}
        name={today.callAt(formatTime(started_at))}
        detail={strings.calls.failed(failed_job.kind, failed_job.error)}
        status={<Tag tone="danger" text={today.notProcessed} />}
      />
    )),
    ...waiting.messages.map(({ id, started_at, proposal_id, template, status, reason }) => (
      <WaitingLine
        key={id}
        to={href("/approvals/:id", { id: proposal_id })}
        name={today.message(humanise(template))}
        detail={`${today.callAt(formatTime(started_at))}. ${explainReason(reason)}`}
        status={<Tag tone="danger" text={notifications.statuses[status]} />}
      />
    )),
    ...waiting.values.map(({ id, call_id, started_at, field_key }) => (
      <WaitingLine
        key={id}
        to={href("/calls/:id", { id: call_id })}
        name={humanise(field_key)}
        detail={today.checkIn(formatTime(started_at))}
        status={<Tag tone="danger" text={evidence.statuses.needs_review} />}
      />
    )),
  ];
  if (lines.length === 0) return null;
  return (
    <Section title={today.problems}>
      <ul className="items">{showsAll ? lines : lines.slice(0, SHOWN)}</ul>
      {lines.length > SHOWN && (
        <div>
          <Button aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
            {showsAll ? today.showFewer : today.showAll(lines.length)}
          </Button>
        </div>
      )}
    </Section>
  );
}
