import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { strings } from "../../strings/index.ts";
import { ProposalStatusTag } from "../approvals/ProposalStatusTag.tsx";
import { summaryOf } from "../approvals/summary.ts";
import { becameOf, newestFirst, whenOf, type Became, type Requests } from "../calls/became.ts";
import { CallStateTag } from "../calls/CallStateTag.tsx";
import { Part } from "./Block.tsx";

import { fewCallsQuery, fewRequestsQuery, listOf, type Scope } from "./queries.ts";

const { calls: callWords, common, dashboard } = strings;
const { few } = dashboard;

interface TheCallsProps {
  scope: Scope;
  talk: Schemas["Talk"];
}

/** Section 2 while there are only a few calls: each of them, and what it became. */
export function TheCalls({ scope, talk }: TheCallsProps) {
  const query = useQuery(fewCallsQuery(scope));
  const asked = useQuery(fewRequestsQuery(scope));
  const isComplete = !asked.isError && !asked.data?.next_before;
  const requests: Requests = isComplete ? asked.data?.items : null;
  const isOneDay = scope.days.first === scope.days.last;
  return (
    <section className="few-calls" aria-label={few.title}>
      <div className="dash-sub">
        <h3>{few.title}</h3>
        <Link className="text-link small" href={listOf("/calls", scope, { outcome: "attempted" })}>
          {few.openAll}
        </Link>
      </div>
      <Part name={few.title} query={query}>
        {({ items }) => (
          <ul className="call-rows">
            {newestFirst(items).map((call) => (
              <li key={call.id}>
                <Row call={call} time={whenOf(call, isOneDay)} became={becameOf(call, requests)} />
              </li>
            ))}
          </ul>
        )}
      </Part>
      {!isComplete && (
        <div className="few-failed" role="alert">
          <p>{few.failed}</p>
          <Button size="small" isBusy={asked.isFetching} onClick={() => void asked.refetch()}>
            {common.tryAgain}
          </Button>
        </div>
      )}
      <p className="faint small">{few.note(talk.minutes)}</p>
    </section>
  );
}

interface RowProps {
  call: Schemas["CallSummary"];
  time: string;
  became: Became;
}

function Row({ call, time, became }: RowProps) {
  const { id, contact_name, playbook, state, manager_answered } = call;
  return (
    <Link className="call-row" href={href("/calls/:id", { id })}>
      <span className="call-time">{time}</span>
      <strong className="call-who">
        <PlainText text={contact_name} />
      </strong>
      <span className="call-playbook">{playbook}</span>
      <div className="call-became">
        <What became={became} />
        {manager_answered === false && (
          <span className="pressing small">{callWords.manager.missed}</span>
        )}
      </div>
      <span className="call-state">
        {became.kind === "request" ? (
          <ProposalStatusTag status={became.request.status} />
        ) : (
          <CallStateTag state={state} />
        )}
      </span>
    </Link>
  );
}

function What({ became }: { became: Became }) {
  if (became.kind === "loading") return <Bones lines={1} />;
  if (became.kind === "none") return <span className="muted">{few.noRequest}</span>;
  if (became.kind !== "request") return null;
  const { request, more } = became;
  return (
    <span>
      <PlainText text={summaryOf(request)} />
      {more > 0 && ` ${few.andMore(more)}`}
    </span>
  );
}
