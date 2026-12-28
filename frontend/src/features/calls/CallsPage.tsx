import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { BulkBar } from "../../components/BulkBar.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { clearAll, hasAtMost, noMatch } from "../../components/emptyList.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Tag } from "../../components/Tag.tsx";
import { optionsFrom, Toolbar, type Filter } from "../../components/Toolbar.tsx";
import { useDownload } from "../../components/useDownload.ts";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { useSelection } from "../../components/useSelection.ts";
import { formatTime, todayInIndia } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { dayName } from "../approvals/days.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { lengthOf, timeOf } from "./callState.ts";
import { CallStateTag } from "./CallStateTag.tsx";
import { CALLS_KEY } from "./queries.ts";
import { WordsSearch } from "./WordsSearch.tsx";
import { useLinkedCalls } from "./useLinkedCalls.ts";

const { calls, playbooks } = strings;
const LIST_ID = "calls";
/** All in sight at once, so nobody has to search. */
const FEW = 3;

type Call = Schemas["CallSummary"];

const COLUMNS: Column<Call>[] = [
  {
    key: "contact",
    header: calls.contact,
    cell: ({ contact_name }) => contact_name,
    phone: "title",
  },
  {
    key: "time",
    header: calls.time,
    cell: (call) => <span className="no-wrap">{formatTime(timeOf(call))}</span>,
    phone: "detail",
  },
  {
    key: "playbook",
    header: calls.playbookLabel,
    cell: (call) => (
      <>
        {call.playbook}
        {/* Beside the state it would leave no room for the name. */}
        <Missed call={call} className="mt-1 hidden max-sm:block" />
      </>
    ),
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
    cell: (call) => (
      <>
        <CallStateTag state={call.state} />
        <Missed call={call} className="mt-1 block max-sm:hidden" />
      </>
    ),
    phone: "status",
  },
];

/** The manager did not take a caller who asked for a person, so somebody has to call back. */
function Missed({ call, className }: { call: Call; className: string }) {
  if (call.manager_answered !== false) return null;
  return (
    <span className={className}>
      <Tag tone="attention" icon="calls" text={calls.manager.missedShort} />
    </span>
  );
}

function dayOf(call: Call): string {
  return dayName(todayInIndia(new Date(timeOf(call))));
}

export function CallsPage() {
  // Not in the address: a search can hold a person's name.
  const [q, setSearch] = useState("");
  const [searchIn, setSearchIn] = useState<keyof typeof calls.searchModes>("names");
  const [directionParam, setDirection] = useSearchParam("direction");
  const [stateParam, setState] = useSearchParam("state");
  const [outcomeParam, setOutcome] = useSearchParam("outcome");
  const [dateParam, setDate] = useSearchParam("date");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const linked = useLinkedDays();
  const asked = useLinkedCalls();
  const { data: known = [] } = useQuery(playbooksQuery);
  const filters = {
    q: q || null,
    direction: knownKey(calls.directions, directionParam),
    state: knownKey(calls.states, stateParam),
    outcome: knownKey(calls.outcomes, outcomeParam),
    date: dayFrom(dateParam),
    ...linked.days,
    ...asked.filters,
    playbook: playbook || null,
  };
  const isFiltered = Object.values(filters).some((value) => value !== null);
  const query = usePages({
    queryKey: [...CALLS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/calls", { query: { ...cursor, ...filters }, signal }),
  });
  const selection = useSelection(query.data, query);
  const excel = useDownload("/api/v1/calls/export.xlsx");
  const isEmpty = hasAtMost(0, query, isFiltered);
  const isShort = hasAtMost(FEW, query, isFiltered);
  const choices: Filter[] = [
    ...linked.filters,
    ...asked.pills,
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
  ];
  const startTest = (
    <Link className="button dark" href="/calls/new">
      {calls.startTest}
    </Link>
  );
  return (
    <Page
      title={calls.title}
      views={
        searchIn === "names" && (
          <Segmented
            look="views"
            label={calls.direction}
            options={[
              { value: "", label: calls.allCalls },
              { value: "inbound", label: calls.directions.inbound },
              { value: "outbound", label: calls.directions.outbound },
            ]}
            value={filters.direction ?? ""}
            onChange={setDirection}
          />
        )
      }
      aside={!isEmpty && startTest}
    >
      {!isShort && !isEmpty && (
        <Segmented
          label={calls.searchIn}
          options={[
            { value: "names", label: calls.searchModes.names },
            { value: "words", label: calls.searchModes.words },
          ]}
          value={searchIn}
          onChange={setSearchIn}
        />
      )}
      {searchIn === "words" ? (
        <WordsSearch />
      ) : (
        <>
          {!isEmpty && (
            <Toolbar
              {...(!isShort && {
                search: { label: calls.search, value: q, onChange: setSearch },
                filters: choices,
              })}
            >
              <DownloadButton isBusy={excel.isBusy} onClick={() => excel.submit(filters)} />
              <PickButton {...selection.picking} />
            </Toolbar>
          )}
          <ErrorNotice error={excel.error} />
          <div id={LIST_ID} tabIndex={-1}>
            <DataTable
              label={calls.title}
              columns={COLUMNS}
              query={query}
              groupOf={dayOf}
              empty={
                isFiltered
                  ? noMatch(calls.noMatch, LIST_ID, () => {
                      setSearch("");
                      setDirection("");
                      clearAll(choices);
                    })
                  : { icon: "calls", ...calls.empty, children: startTest }
              }
              rowName={({ contact_name }) => contact_name}
              rowHref={({ id }) => href("/calls/:id", { id })}
              selection={selection.table}
              menu={(call) => [excel.actionFor([call])]}
            />
          </div>
          <BulkBar
            count={selection.chosen.length}
            listId={LIST_ID}
            hasOtherPages={selection.hasOtherPages}
            onClear={selection.clear}
            actions={[{ ...excel.actionFor(selection.chosen), look: "main" }]}
          />
        </>
      )}
    </Page>
  );
}
