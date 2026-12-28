import { useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { BulkBar } from "../../components/BulkBar.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { clearAll, hasAtMost, noMatch } from "../../components/emptyList.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Segmented } from "../../components/Segmented.tsx";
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
import { becameOf, useRequestsOf, type Requests } from "./became.ts";
import { callersToCallBack } from "./callBacks.ts";
import { CameOfIt, CameOfItTag } from "./CameOfIt.tsx";
import { Who } from "../contacts/Who.tsx";
import { CALLS_KEY } from "./queries.ts";
import { WordsSearch } from "./WordsSearch.tsx";
import { useLinkedCalls } from "./useLinkedCalls.ts";

const { calls, playbooks } = strings;
const LIST_ID = "calls";
/** All in sight at once, so nobody has to search. */
const FEW = 3;
const MOST_NAMED = 2;

type Call = Schemas["CallSummary"];

function columnsOf(requests: Requests): readonly Column<Call>[] {
  return [
    {
      key: "contact",
      header: calls.contact,
      cell: (call) => (
        <Who name={call.contact_name}>
          <span className="phone-only">{formatTime(timeOf(call))},&nbsp;</span>
          {calls.directions[call.direction]}, <PlainText text={call.playbook} />
        </Who>
      ),
      phone: "title",
    },
    {
      key: "became",
      header: calls.became,
      cell: (call) => <CameOfIt call={call} became={becameOf(call, requests)} />,
      phone: "detail",
    },
    {
      key: "time",
      header: calls.time,
      cell: (call) => <span className="no-wrap">{formatTime(timeOf(call))}</span>,
    },
    {
      key: "length",
      header: calls.length,
      cell: (call) => <span className="no-wrap">{lengthOf(call) ?? "–"}</span>,
      isNumber: true,
    },
    {
      key: "state",
      header: calls.stateFilter,
      cell: (call) => <CameOfItTag call={call} became={becameOf(call, requests)} />,
      phone: "detail",
    },
  ];
}

/** Who asked for a person and got nobody. Only for the calls on the screen, so without a total. */
function CallBacks({ rows }: { rows: readonly Call[] }) {
  const people = callersToCallBack(rows);
  if (people.length === 0) return null;
  const isMore = people.length > MOST_NAMED;
  return (
    <Notice tone="attention">
      {people.slice(0, MOST_NAMED).map(({ id, contact_name }, index) => (
        <Fragment key={id}>
          {index > 0 && (isMore ? ", " : ` ${calls.callBack.and} `)}
          <Link className="text-link" href={href("/calls/:id", { id })}>
            <PlainText text={contact_name} />
          </Link>
        </Fragment>
      ))}
      {isMore && ` ${calls.callBack.andOthers}`} {calls.callBack.missed}
    </Notice>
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
  const requests = useRequestsOf(query.data);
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
        <div>
          <Segmented
            label={calls.searchIn}
            options={[
              { value: "names", label: calls.searchModes.names },
              { value: "words", label: calls.searchModes.words },
            ]}
            value={searchIn}
            onChange={setSearchIn}
          />
        </div>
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
          <CallBacks rows={query.data ?? []} />
          <div id={LIST_ID} tabIndex={-1}>
            <DataTable
              label={calls.title}
              columns={columnsOf(requests)}
              query={query}
              groupOf={dayOf}
              empty={
                isFiltered
                  ? noMatch(calls.noMatch, LIST_ID, () => {
                      setSearch("");
                      setDirection("");
                      clearAll(choices);
                    })
                  : { isPage: true, ...calls.empty, children: startTest }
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
