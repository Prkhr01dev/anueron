import type { ReactNode } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { ProposalStatusTag } from "../approvals/ProposalStatusTag.tsx";
import { explainReason } from "../notifications/reason.ts";

const { evidence, notifications, today } = strings;

export function WaitingList({ waiting }: { waiting: Schemas["Waiting"] }) {
  const { calls, proposals, values, messages } = waiting;
  if (calls.length + proposals.length + values.length + messages.length === 0) {
    return <EmptyState text={today.nothingWaiting} />;
  }
  return (
    <>
      <Group title={today.failedCalls} count={calls.length}>
        {calls.map(({ call_id, started_at, failed_job }) => (
          <Item
            key={call_id}
            to={href("/calls/:id", { id: call_id })}
            name={today.callAt(formatTime(started_at))}
            detail={strings.calls.failed(failed_job.kind, failed_job.error)}
            status={<Tag tone="danger" text={today.notProcessed} />}
          />
        ))}
      </Group>
      <Group title={today.messages} count={messages.length}>
        {messages.map(({ id, started_at, proposal_id, template, status, reason }) => (
          <Item
            key={id}
            to={href("/approvals/:id", { id: proposal_id })}
            name={humanise(template)}
            detail={`${today.callAt(formatTime(started_at))}. ${explainReason(reason)}`}
            status={<Tag tone="danger" text={notifications.statuses[status]} />}
          />
        ))}
      </Group>
      <Group title={today.proposals} count={proposals.length}>
        {proposals.map(({ id, started_at, action, status }) => (
          <Item
            key={id}
            to={href("/approvals/:id", { id })}
            name={humanise(action)}
            detail={today.callAt(formatTime(started_at))}
            status={<ProposalStatusTag status={status} />}
          />
        ))}
      </Group>
      <Group title={today.values} count={values.length}>
        {values.map(({ id, call_id, started_at, field_key }) => (
          <Item
            key={id}
            to={href("/calls/:id", { id: call_id })}
            name={humanise(field_key)}
            detail={today.callAt(formatTime(started_at))}
            status={<Tag tone="attention" text={evidence.statuses.needs_review} />}
          />
        ))}
      </Group>
    </>
  );
}

function Group({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  if (count === 0) return null;
  return (
    <div>
      <h3>
        {title} ({count})
      </h3>
      <ul className="waiting">{children}</ul>
    </div>
  );
}

interface ItemProps {
  to: string;
  name: string;
  detail?: string;
  status: ReactNode;
}

function Item({ to, name, detail, status }: ItemProps) {
  return (
    <li>
      <Link className="list-row" href={to}>
        <span className="list-main">
          <strong>{name}</strong>
          {detail && <span className="muted">{detail}</span>}
        </span>
        {status}
      </Link>
    </li>
  );
}
