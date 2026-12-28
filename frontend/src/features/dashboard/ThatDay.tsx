import { queryOptions, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatDateTime, formatTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { explainReason } from "../notifications/reason.ts";
import { Panel, PanelBones } from "./Block.tsx";
import { listOf, type Scope } from "./queries.ts";

const { calls, dashboard, notifications } = strings;
const { day } = dashboard;
const SHOWN = 4;
const REFRESH_MS = 30_000;

type Summary = Schemas["DailySummary"];

function summaryQuery({ days: { first }, playbook }: Scope) {
  const query = { date: first, playbook };
  return queryOptions({
    queryKey: ["summary", query],
    queryFn: ({ signal }) => api("get", "/api/v1/summary", { query, signal }),
    staleTime: 0,
    refetchInterval: ({ state }) => (state.data?.status === "so_far" ? REFRESH_MS : false),
  });
}

/** What only a single day has: whether it is final, and each thing in it that still needs a look. */
export function ThatDay({ scope }: { scope: Scope }) {
  const query = useQuery(summaryQuery(scope));
  return (
    <Panel title={day.problems} query={query} loading={<PanelBones lines={2} />}>
      {({ status, updated_at, calls: { connected }, waiting }) => (
        <>
          <p className="card-body muted small">
            {day.statuses[status]} {updated_at && day.changed(formatDateTime(updated_at))}{" "}
            {/* The daily summary does not know directions. */}
            {scope.direction === null && (
              <>
                <Link
                  className="text-link"
                  href={listOf("/calls", scope, { outcome: "connected" })}
                >
                  {day.connected(connected)}
                </Link>{" "}
                {day.connectedEnd}
              </>
            )}
          </p>
          <Problems waiting={waiting} />
        </>
      )}
    </Panel>
  );
}

interface Problem {
  id: string;
  to: string;
  name: string;
  detail: string;
  state: string;
}

function problemsOf(waiting: Summary["waiting"]): Problem[] {
  return [
    ...waiting.calls.map(({ call_id, started_at, failed_job, paused_by }) => ({
      id: call_id,
      to: href("/calls/:id", { id: call_id }),
      name: day.callAt(formatTime(started_at)),
      detail: [
        failed_job && calls.failed(failed_job.kind, failed_job.error),
        paused_by && calls.paused[paused_by],
      ]
        .filter(Boolean)
        .join(" "),
      state: failed_job ? day.notProcessed : day.paused,
    })),
    ...waiting.messages.map(({ id, started_at, proposal_id, template, status, reason }) => ({
      id,
      to: href("/approvals/:id", { id: proposal_id }),
      name: day.message(humanise(template)),
      detail: `${day.callAt(formatTime(started_at))}. ${explainReason(reason)}`,
      state: notifications.statuses[status],
    })),
    ...waiting.values.map(({ id, call_id, started_at, field_key }) => ({
      id,
      to: href("/calls/:id", { id: call_id }),
      name: humanise(field_key),
      detail: day.checkIn(formatTime(started_at)),
      state: strings.evidence.statuses.needs_review,
    })),
  ];
}

function Problems({ waiting }: Pick<Summary, "waiting">) {
  const [showsAll, setShowsAll] = useState(false);
  const problems = problemsOf(waiting);
  if (problems.length === 0) {
    return (
      <p className="nothing-waits">
        <Icon name="check" />
        {day.noProblems}
      </p>
    );
  }
  return (
    <>
      <ul className="problems">
        {problems.slice(0, showsAll ? undefined : SHOWN).map(({ id, to, name, detail, state }) => (
          <li key={id}>
            <Link href={to}>
              <strong>{name}</strong>
              <span className="muted small">{detail}</span>
              <Tag tone="attention" text={state} />
            </Link>
          </li>
        ))}
      </ul>
      {problems.length > SHOWN && (
        <div className="rows-foot">
          <Button size="small" aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
            {showsAll ? dashboard.showFewer : dashboard.showAll(problems.length)}
          </Button>
        </div>
      )}
    </>
  );
}
