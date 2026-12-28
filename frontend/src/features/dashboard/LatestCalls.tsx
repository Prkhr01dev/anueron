import type { UseQueryResult } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { RowBones } from "../../components/Row.tsx";
import { Timeline } from "../../components/Timeline.tsx";
import { strings } from "../../strings/index.ts";
import { isOpen } from "../approvals/queries.ts";
import { becameOf, newestFirst, useRequestsOf } from "../calls/became.ts";
import { timeOf } from "../calls/callState.ts";
import { CameOfIt, CameOfItTag } from "../calls/CameOfIt.tsx";
import { Panel } from "./Block.tsx";
import { listOf, type Scope } from "./queries.ts";

type Calls = Schemas["Page_CallSummary_"];

const { latest } = strings.dashboard;
const SHOWN = 5;

interface LatestCallsProps {
  query: UseQueryResult<Calls>;
  /** Of all calls on these days, not only of those that are listed. */
  count: number;
  scope: Scope;
}

export function LatestCalls({ query, count, scope }: LatestCallsProps) {
  const newest = query.data && newestFirst(query.data.items).slice(0, SHOWN);
  const requests = useRequestsOf(newest);
  return (
    <Panel
      title={latest.title}
      aside={
        <Link className="text-link small" href={listOf("/calls", scope, { outcome: "attempted" })}>
          {latest.all(count)}
        </Link>
      }
      query={{ ...query, data: newest }}
      loading={<RowBones rows={SHOWN} />}
    >
      {(calls) => (
        <Timeline
          label={latest.title}
          moments={calls.map((call) => {
            const became = becameOf(call, requests);
            const isWaiting = became.kind === "request" && isOpen(became.request);
            return {
              id: call.id,
              at: timeOf(call),
              icon: call.direction === "inbound" ? "calls" : "run",
              needsAttention: isWaiting || call.manager_answered === false,
              title: call.contact_name,
              text: <CameOfIt call={call} became={became} />,
              tag: <CameOfItTag call={call} became={became} />,
              href: href("/calls/:id", { id: call.id }),
            };
          })}
        />
      )}
    </Panel>
  );
}
