import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Page } from "../../components/Page.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { doneIn, resultOf } from "./progress.ts";
import { RUNS_KEY } from "./queries.ts";
import { RunStateTag } from "./RunStateTag.tsx";

type Run = Schemas["RunSummary"];

const { runs } = strings;

const COLUMNS: readonly Column<Run>[] = [
  { key: "playbook", header: runs.playbook, cell: ({ playbook }) => playbook, phone: "title" },
  {
    key: "created",
    header: runs.created,
    cell: ({ created_at }) => formatDayTime(created_at),
    phone: "detail",
  },
  {
    key: "progress",
    header: runs.progress,
    cell: ({ counts, people }) => runs.done(doneIn(counts), people),
    phone: "detail",
  },
  {
    key: "result",
    header: runs.result,
    cell: ({ counts }) => <span className="muted">{resultOf(counts)}</span>,
    phone: "detail",
  },
  {
    key: "state",
    header: runs.state,
    cell: ({ state }) => <RunStateTag state={state} />,
    phone: "status",
  },
];

export function RunsPage() {
  const isOwner = useUser().role === "owner";
  const query = usePages({
    queryKey: [...RUNS_KEY, "list"],
    load: (cursor, signal) => api("get", "/api/v1/runs", { query: cursor, signal }),
  });
  return (
    <Page
      title={runs.title}
      intro={runs.intro}
      aside={
        isOwner && (
          <Link className="button dark" href="/runs/new">
            {runs.callPeople}
          </Link>
        )
      }
    >
      <DataTable
        label={runs.title}
        columns={COLUMNS}
        query={query}
        empty={{
          icon: "run",
          ...runs.empty,
          ...(isOwner && {
            text: runs.emptyForOwner,
            children: (
              <Link className="button" href="/runs/new">
                {runs.callPeople}
              </Link>
            ),
          }),
        }}
        rowName={({ playbook, created_at }) => `${playbook}, ${formatDayTime(created_at)}`}
        rowHref={({ id }) => href("/runs/:id", { id })}
      />
    </Page>
  );
}
