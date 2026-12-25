import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { formatDayTime } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { lengthOf } from "./callState.ts";
import { CallStateTag } from "./CallStateTag.tsx";
import { callerOf, CALLS_KEY } from "./queries.ts";

const { calls, playbooks } = strings;

type Call = Schemas["CallSummary"];

const COLUMNS: Column<Call>[] = [
  { key: "contact", header: calls.contact, cell: callerOf, phone: "title" },
  {
    key: "time",
    header: calls.time,
    cell: ({ started_at, created_at }) => formatDayTime(started_at ?? created_at),
    phone: "detail",
  },
  {
    key: "playbook",
    header: calls.playbookLabel,
    cell: ({ playbook }) => playbook,
    phone: "detail",
  },
  {
    key: "direction",
    header: calls.direction,
    cell: ({ direction }) => calls.directions[direction],
  },
  {
    key: "length",
    header: calls.length,
    cell: (call) => lengthOf(call) ?? "–",
    isNumber: true,
  },
  {
    key: "state",
    header: calls.stateFilter,
    cell: ({ state }) => <CallStateTag state={state} />,
    phone: "status",
  },
];

export function CallsPage() {
  // Not in the address: a search can hold a person's name.
  const [q, setSearch] = useState("");
  const [directionParam, setDirection] = useSearchParam("direction");
  const [stateParam, setState] = useSearchParam("state");
  const [outcomeParam, setOutcome] = useSearchParam("outcome");
  const [dateParam, setDate] = useSearchParam("date");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const { data: known = [] } = useQuery(playbooksQuery);
  const filters = {
    q: q || null,
    direction: knownKey(calls.directions, directionParam),
    state: knownKey(calls.states, stateParam),
    outcome: knownKey(calls.outcomes, outcomeParam),
    date: dayFrom(dateParam),
    playbook: playbook || null,
  };
  const isFiltered = Object.values(filters).some((value) => value !== null);
  const query = usePages({
    queryKey: [...CALLS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/calls", { query: { ...cursor, ...filters }, signal }),
  });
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
      <div className="list-controls">
        <Segmented
          label={calls.direction}
          options={[
            { value: "", label: calls.allCalls },
            { value: "inbound", label: calls.directions.inbound },
            { value: "outbound", label: calls.directions.outbound },
          ]}
          value={filters.direction ?? ""}
          onChange={setDirection}
        />
        <Toolbar
          search={{ label: calls.search, value: q, onChange: setSearch }}
          filters={[
            {
              key: "date",
              type: "date",
              label: calls.dayFilter,
              value: filters.date ?? "",
              onChange: setDate,
            },
            {
              key: "playbook",
              label: playbooks.filter,
              value: playbook,
              options: known.map(({ id, name }) => ({ value: id, label: name })),
              onChange: setPlaybook,
            },
            {
              key: "outcome",
              label: calls.outcomeFilter,
              value: filters.outcome ?? "",
              options: optionsFrom(calls.outcomes),
              onChange: setOutcome,
            },
            {
              key: "state",
              label: calls.stateFilter,
              value: filters.state ?? "",
              options: optionsFrom(calls.states),
              onChange: setState,
            },
          ]}
        />
      </div>
      <DataTable
        label={calls.title}
        columns={COLUMNS}
        query={query}
        empty={isFiltered ? calls.emptyFiltered : calls.empty}
        rowName={callerOf}
        rowHref={({ id }) => href("/calls/:id", { id })}
      />
    </Page>
  );
}
