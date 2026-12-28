import { api, type Schemas } from "../../api/client.ts";
import { usePages, type Pages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { hasAtMost } from "../../components/emptyList.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { HowItWorks } from "./HowItWorks.tsx";
import { RoundCard } from "./RoundCard.tsx";
import { reachedIn } from "./progress.ts";
import { RUNS_KEY } from "./queries.ts";
import { RunBar } from "./RunBar.tsx";
import { RunStateTag } from "./RunStateTag.tsx";

type Run = Schemas["RunSummary"];

const { runs } = strings;

/** Up to so many, each has a card. More are easier to find in a table. */
const MOST_CARDS = 6;
/** Below this there is room to say how it works. */
const FEW = 3;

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
    cell: (run) => (
      <>
        {runs.reached(reachedIn(run.counts), run.people)}
        <RunBar run={run} />
      </>
    ),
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
      aside={isOwner && !hasAtMost(0, query, false) && <NewRound />}
    >
      {hasAtMost(MOST_CARDS, query, false) ? <Cards query={query} /> : <AllRounds query={query} />}
    </Page>
  );
}

function Cards({ query }: { query: Pages<Run> }) {
  const isOwner = useUser().role === "owner";
  return (
    <QueryView query={query}>
      {(rounds) =>
        rounds.length === 0 ? (
          <>
            <EmptyState isPage {...runs.empty} {...(isOwner && { text: runs.emptyForOwner })}>
              {isOwner && <NewRound />}
            </EmptyState>
            {isOwner && <HowItWorks />}
          </>
        ) : (
          <div className="round-cards">
            {rounds.map((run) => (
              <RoundCard key={run.id} run={run} />
            ))}
            {rounds.length < FEW && <HowItWorks />}
          </div>
        )
      }
    </QueryView>
  );
}

function AllRounds({ query }: { query: Pages<Run> }) {
  return (
    <DataTable
      label={runs.title}
      columns={COLUMNS}
      query={query}
      empty={runs.empty}
      rowName={({ playbook, created_at }) => `${playbook}, ${formatDayTime(created_at)}`}
      rowHref={({ id }) => href("/runs/:id", { id })}
    />
  );
}

function NewRound() {
  return (
    <Link className="button dark" href="/runs/new">
      {runs.newRound}
    </Link>
  );
}
