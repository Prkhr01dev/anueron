import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { TextField } from "../../components/Field.tsx";
import { Page } from "../../components/Page.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { StatusFilter } from "../../components/StatusFilter.tsx";
import { formatDateTime } from "../../format.ts";
import { dayFrom, isDay } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { PlaybookFilter } from "../playbooks/PlaybookFilter.tsx";
import { CallStateTag } from "./CallStateTag.tsx";
import { CALLS_KEY } from "./queries.ts";

const { calls } = strings;

export function CallsPage() {
  const [stateParam, setState] = useSearchParam("state");
  const [outcomeParam, setOutcome] = useSearchParam("outcome");
  const [dateParam, setDate] = useSearchParam("date");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const filters = {
    state: knownKey(calls.states, stateParam),
    outcome: knownKey(calls.outcomes, outcomeParam),
    date: dayFrom(dateParam),
    playbook: playbook || null,
  };
  const isFiltered = Object.values(filters).some((value) => value !== null);
  return (
    <Page
      title={calls.title}
      intro={calls.intro}
      aside={
        <Link className="button dark" href="/calls/new">
          {calls.startTest}
        </Link>
      }
    >
      <div className="filters">
        <TextField
          label={calls.dayFilter}
          type="date"
          value={isDay(dateParam) ? dateParam : ""}
          onChange={setDate}
        />
        <PlaybookFilter value={playbook} onChange={setPlaybook} />
        <StatusFilter
          label={calls.outcomeFilter}
          names={calls.outcomes}
          value={filters.outcome ?? ""}
          onChange={setOutcome}
        />
        <StatusFilter
          label={calls.stateFilter}
          names={calls.states}
          value={filters.state ?? ""}
          onChange={setState}
        />
      </div>
      <PagedList
        label={calls.title}
        empty={isFiltered ? calls.emptyFiltered : calls.empty}
        queryKey={[...CALLS_KEY, "list", filters]}
        load={(cursor, signal) =>
          api("get", "/api/v1/calls", { query: { ...cursor, ...filters }, signal })
        }
      >
        {(call) => <CallRow {...call} />}
      </PagedList>
    </Page>
  );
}

function CallRow({
  id,
  playbook,
  direction,
  source,
  started_at,
  created_at,
  state,
}: Schemas["CallSummary"]) {
  return (
    <Link className="list-row" href={href("/calls/:id", { id })}>
      <span className="list-main">
        <strong>{playbook}</strong>
        <span className="muted">
          {calls.directions[direction]}, {calls.sources[source].toLowerCase()} ·{" "}
          {formatDateTime(started_at ?? created_at)}
        </span>
      </span>
      <CallStateTag state={state} />
    </Link>
  );
}
