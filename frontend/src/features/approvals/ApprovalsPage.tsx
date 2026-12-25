import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, urlOf } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { moveFocus } from "../../app/announce.ts";
import { navigate, useSearchParam } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { useUser } from "../../app/user.ts";
import { BulkBar } from "../../components/BulkBar.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { SplitView } from "../../components/SplitView.tsx";
import { Toolbar } from "../../components/Toolbar.tsx";
import { useSelection } from "../../components/useSelection.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { ApprovalDetail } from "./ApprovalDetail.tsx";
import { canSelect, type Decision } from "./bulk.ts";
import { BulkDecision } from "./BulkDecision.tsx";
import { Inbox, rowId } from "./Inbox.tsx";
import { openCountQuery, PROPOSALS_KEY } from "./queries.ts";

const { approvals, playbooks } = strings;

/** Takes the focus once several requests were decided: the bar with the buttons has gone. */
const LIST_ID = "requests";

const TABS = ["waiting", "approved", "declined", "all"] as const;
type Tab = (typeof TABS)[number];

/** The list, with the chosen request beside it. Without a choice, wide screens show the first. */
export function ApprovalsPage({ id }: { id?: string }) {
  const isPhone = useIsPhone();
  const { role } = useUser();
  // Stays with the one it showed first: after a decision that one may have left the list.
  const [first, setFirst] = useState<string>();
  // A new list starts again from its own first request.
  const { filters, isFiltered, tab, setTab, search, toolbar } = useFilters(() =>
    setFirst(undefined),
  );
  const query = usePages({
    queryKey: [...PROPOSALS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/proposals", { query: { ...cursor, ...filters }, signal }),
  });
  const open = useQuery(openCountQuery);
  const selection = useSelection(query.data?.filter((row) => canSelect(role, row)));
  // With the requests as they were chosen: the list changes while they are being decided.
  const [deciding, setDeciding] = useState<{ decision: Decision; ids: string[] } | null>(null);

  const firstRow = query.isPlaceholderData ? undefined : query.data?.[0]?.id;
  if (!first && firstRow) setFirst(firstRow);
  const shownId = id ?? (isPhone ? undefined : first);
  const next = query.data?.find(
    (row) => row.id !== shownId && row.status !== "approved" && row.status !== "declined",
  );
  useFocusOnReturn(id, isPhone);

  const decide = (decision: Decision) =>
    setDeciding({ decision, ids: selection.chosen.map(({ id }) => id) });

  const list = (
    <div className="column" id={LIST_ID} tabIndex={-1} role="group" aria-label={approvals.title}>
      <div className="list-controls">
        <Segmented
          label={approvals.statusFilter}
          options={TABS.map((value) => ({
            value,
            label: approvals.tabs[value],
            count: value === "waiting" && !isFiltered ? open.data?.count : undefined,
          }))}
          value={tab}
          onChange={setTab}
        />
        <Toolbar {...toolbar}>
          <PickButton {...selection.picking} />
        </Toolbar>
      </div>
      <QueryView query={query}>
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState
              text={isFiltered || tab !== "waiting" ? approvals.emptyFiltered : approvals.empty}
            />
          ) : (
            <Inbox
              rows={rows}
              query={query}
              shownId={shownId}
              search={search}
              selection={selection.table}
            />
          )
        }
      </QueryView>
    </div>
  );

  return (
    <Page title={approvals.title} intro={approvals.intro}>
      <SplitView
        isDetailOpen={id !== undefined}
        list={list}
        detail={
          shownId ? (
            <ApprovalDetail
              key={shownId}
              id={shownId}
              listHref={`/approvals${search}`}
              nextId={next?.id}
              search={search}
            />
          ) : (
            <EmptyState text={approvals.nothingChosen} />
          )
        }
      />
      <BulkBar
        count={selection.chosen.length}
        onClear={selection.clear}
        listId={LIST_ID}
        actions={[
          {
            label: approvals.approve,
            icon: "check",
            look: "main",
            onSelect: () => decide("approved"),
          },
          { label: approvals.decline, icon: "close", onSelect: () => decide("declined") },
        ]}
      />
      {deciding && (
        <BulkDecision
          {...deciding}
          onCancel={() => setDeciding(null)}
          onDone={() => {
            setDeciding(null);
            selection.clear();
            moveFocus(LIST_ID);
          }}
        />
      )}
    </Page>
  );
}

/** What the address asks for, and the search. */
function useFilters(onChange: () => void) {
  // Not in the address: a search can hold a person's name.
  const [q, setQ] = useState("");
  const [status] = useSearchParam("status");
  const [day] = useSearchParam("date");
  const [playbook] = useSearchParam("playbook");
  const { data = [] } = useQuery(playbooksQuery);
  const date = dayFrom(day);
  const known = knownKey(approvals.statuses, status);
  const isOpen = known === "ready" || known === "needs_review";
  const tab: Tab = status === "all" ? "all" : known && !isOpen ? known : "waiting";
  const shownStatus = known ?? (status === "all" ? "all" : "");

  /** Goes back to the list. Reads the address itself, because several may change at once. */
  function change(name: string, value: string): void {
    onChange();
    const current = Object.fromEntries(new URLSearchParams(location.search));
    navigate(`/approvals${searchOf({ ...current, [name]: value })}`, { replace: true });
  }

  return {
    tab,
    setTab: (tab: Tab) => change("status", tab === "waiting" ? "" : tab),
    /** For links to one request, which keep the list as it is. */
    search: searchOf({ status: shownStatus, date: date ?? "", playbook }),
    /** Narrower than its tab. */
    isFiltered: q !== "" || date !== null || playbook !== "" || isOpen,
    filters: {
      status: known,
      is_open: tab === "waiting" ? true : null,
      q: q || null,
      date,
      playbook: playbook || null,
    },
    toolbar: {
      search: {
        label: approvals.search,
        value: q,
        onChange: (text: string) => {
          onChange();
          setQ(text);
        },
      },
      filters: [
        {
          key: "status",
          label: approvals.canApprove,
          value: isOpen ? known : "",
          options: [
            { value: "ready", label: approvals.statuses.ready },
            { value: "needs_review", label: approvals.statuses.needs_review },
          ],
          onChange: (value: string) => change("status", value),
        },
        {
          key: "playbook",
          label: playbooks.filter,
          value: playbook,
          options: data.map(({ id, name }) => ({ value: id, label: name })),
          onChange: (value: string) => change("playbook", value),
        },
        {
          key: "date",
          type: "date" as const,
          label: strings.calls.dayFilter,
          value: date ?? "",
          onChange: (value: string) => change("date", value),
        },
      ],
    },
  };
}

function searchOf(values: Record<string, string>): string {
  const query = Object.fromEntries(Object.entries(values).filter(([, value]) => value));
  return urlOf("", { query });
}

/** On a phone the list comes back in place of the request, so the focus returns to its row. */
function useFocusOnReturn(id: string | undefined, isPhone: boolean): void {
  const last = useRef(id);
  useEffect(() => {
    if (!id && last.current && isPhone) moveFocus(rowId(last.current));
    last.current = id;
  }, [id, isPhone]);
}
