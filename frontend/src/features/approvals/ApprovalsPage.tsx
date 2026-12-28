import { useIsMutating, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link, navigate } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { useKeys } from "../../app/useKeys.ts";
import { useUser } from "../../app/user.ts";
import { Bones } from "../../components/Bones.tsx";
import { BulkBar } from "../../components/BulkBar.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Page } from "../../components/Page.tsx";
import { Paged } from "../../components/Paged.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { toast } from "../../components/toast.ts";
import { useSelection } from "../../components/useSelection.ts";
import { strings } from "../../strings/index.ts";
import { ORDER_ID, orderFrom } from "../orders/queries.ts";
import { ApprovalDetail } from "./ApprovalDetail.tsx";
import { BulkDecision } from "./BulkDecision.tsx";
import { canSelect, type Decision } from "./bulk.ts";
import { Inbox, nameOf, rowId } from "./Inbox.tsx";
import { ListTools, SEARCH_ID } from "./ListTools.tsx";
import { LIST_ID, openCountQuery, PROPOSALS_KEY, REQUEST_ID } from "./queries.ts";
import { useFilters, type View } from "./useFilters.ts";

const { approvals, orders } = strings;

const COUNTS = {
  waiting: "count",
  ready: "ready",
  needs_review: "needs_review",
  decided: "decided",
} as const satisfies Record<View, keyof Schemas["OpenProposals"]>;

const VIEWS = Object.keys(approvals.viewNames) as View[];

/** The list, with the chosen request beside it. Without a choice, wide screens show the first. */
export function ApprovalsPage({ id }: { id?: string }) {
  const isPhone = useIsPhone();
  const { role } = useUser();
  const client = useQueryClient();
  // Stays with the one it showed first: after a decision that one may have left the list.
  const [first, setFirst] = useState<{ id: string; place: string }>();
  const open = useQuery(openCountQuery);
  // A new list starts again from its own first request.
  const asked = useFilters(() => setFirst(undefined), open.data?.decided_from);
  const { view, search, filters, isFiltered } = asked;
  const query = usePages({
    queryKey: [...PROPOSALS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/proposals", {
        query: { ...cursor, ...filters },
        signal,
      }),
  });
  const rows = query.data ?? [];

  const selectable = rows.filter((row) => canSelect(role, row));
  const { chosen, clear, table, hasOtherPages } = useSelection(selectable, query);
  const lastPicked = useRef<string>(undefined);
  // With the requests as they were chosen: the list changes while they are being decided.
  const [deciding, setDeciding] = useState<{ decision: Decision; ids: string[] } | null>(null);

  /** The request whose step is open. Leaving it for another one ends the step. */
  const [stepOn, setStepOn] = useState<string | null>(null);
  const firstRow = query.isPlaceholderData ? undefined : rows[0]?.id;
  // Another page shows its own first request, but never in place of one that is being changed.
  const isOver = !first || (first.place !== query.place && first.id !== stepOn);
  if (isOver && firstRow) setFirst({ id: firstRow, place: query.place });
  const shownId = id ?? (isPhone ? undefined : first?.id);
  const nextId = nextOpen(rows, shownId);
  /** What is on the screen now, for an answer that comes after somebody has left. */
  const onScreen = useRef<string>(undefined);
  useEffect(() => {
    onScreen.current = shownId;
    return () => {
      onScreen.current = undefined;
    };
  }, [shownId]);
  const isSaving = useIsMutating() > 0;
  useFocusOnReturn(id, isPhone);

  const hrefOf = (request: string) => href("/approvals/:id", { id: request }) + search;

  function pick(request: string, isRange: boolean): void {
    const ids = selectable.map((row) => row.id);
    const next = new Set(table.ids);
    const [from = -1, to = -1] = [ids.indexOf(lastPicked.current ?? ""), ids.indexOf(request)].sort(
      (one, other) => one - other,
    );
    const isOn = !next.has(request);
    for (const each of isRange && from >= 0 ? ids.slice(from, to + 1) : [request]) {
      if (isOn) next.add(each);
      else next.delete(each);
    }
    lastPicked.current = request;
    table.onChange(next);
  }

  function move(by: number): void {
    const target = rows[rows.findIndex((row) => row.id === shownId) + by];
    if (!target || (by < 0 && target.id === shownId)) return;
    navigate(hrefOf(target.id), { replace: true });
    document.getElementById(rowId(target.id))?.scrollIntoView({ block: "nearest" });
  }

  async function goOn(decided: Schemas["ProposalDetail"]): Promise<void> {
    const text = approvals.decidedToast(approvals.statuses[decided.status], nameOf(decided));
    // Whoever has gone somewhere else meanwhile stays there.
    const isHere = () => onScreen.current === decided.id;
    const wasHere = isHere();
    if (wasHere && nextId) {
      setFirst(undefined);
      navigate(isPhone ? `/approvals${search}` : hrefOf(nextId), { replace: !isPhone });
    }
    const order = await orderFrom(client, decided);
    const orderHref = order && href("/orders/:id", { id: order.id });
    if (isHere() && !nextId) {
      // Nothing else waits, so the work goes on with what was approved.
      setFirst(undefined);
      navigate(orderHref ?? `/approvals${search}`, { replace: !isPhone && !orderHref });
      toast(text, orderHref ? ORDER_ID : isPhone ? LIST_ID : REQUEST_ID);
      return;
    }
    const link = orderHref ? { href: orderHref, label: orders.view, focusId: ORDER_ID } : undefined;
    toast(text, wasHere ? (isPhone ? LIST_ID : REQUEST_ID) : undefined, link);
  }

  const hasStep = stepOn !== null && stepOn === shownId;
  const shownRow = selectable.find((row) => row.id === shownId);
  useKeys({
    "/": () => document.getElementById(SEARCH_ID)?.focus(),
    ...(!hasStep && { j: () => move(1), k: () => move(-1) }),
    ...(!hasStep && shownRow && { x: () => pick(shownRow.id, false) }),
  });
  const decide = (decision: Decision) =>
    setDeciding({ decision, ids: chosen.map((row) => row.id) });

  const isNothing = query.data?.length === 0 && view === "waiting" && !isFiltered && !id;
  return (
    <Page
      title={approvals.title}
      isFullWidth
      views={
        // On a phone the request stands in place of the list, so there is nothing to choose from.
        !(isPhone && id) && (
          <Segmented
            look="views"
            label={approvals.views}
            options={VIEWS.map((value) => ({
              value,
              label: approvals.viewNames[value],
              count: open.data?.[COUNTS[value]],
            }))}
            value={view}
            onChange={asked.setView}
          />
        )
      }
    >
      {isNothing && !query.isPlaceholderData ? (
        <EmptyState icon="approvals" title={approvals.empty.title} text={approvals.empty.text}>
          <Link className="button quiet" href="/playbooks">
            {approvals.empty.playbooks}
          </Link>
        </EmptyState>
      ) : (
        <div className={id ? "triage opened" : "triage"}>
          <section
            className="list-pane"
            id={LIST_ID}
            tabIndex={-1}
            aria-label={approvals.list}
            // Nothing else can be opened until the answer to a decision is there.
            inert={isSaving}
          >
            <ListTools asked={asked} selectable={selectable} selection={table} />
            <Paged label={approvals.list} pages={query}>
              <QueryView query={query} loading={<Bones lines={18} />}>
                {(shown) =>
                  shown.length === 0 ? (
                    <EmptyState
                      text={isFiltered ? approvals.emptyFiltered : approvals.noneInView}
                    />
                  ) : (
                    <Inbox
                      rows={shown}
                      pages={query}
                      shownId={shownId}
                      search={search}
                      selected={table.ids}
                      onPick={pick}
                    />
                  )
                }
              </QueryView>
            </Paged>
            <BulkBar
              count={chosen.length}
              hasOtherPages={hasOtherPages}
              onClear={clear}
              listId={LIST_ID}
              actions={[
                { label: approvals.decline, onSelect: () => decide("declined") },
                { label: approvals.approve, look: "main", onSelect: () => decide("approved") },
              ]}
            />
          </section>
          <section
            className="request-pane"
            id={REQUEST_ID}
            tabIndex={-1}
            aria-label={approvals.request}
          >
            {shownId ? (
              <ApprovalDetail
                key={shownId}
                id={shownId}
                listHref={`/approvals${search}`}
                nextHref={nextId && hrefOf(nextId)}
                onStep={(isOpen) => setStepOn(isOpen ? shownId : null)}
                onDecided={(decided) => void goOn(decided)}
              />
            ) : (
              query.data && <EmptyState text={approvals.nothingChosen} />
            )}
          </section>
        </div>
      )}
      {deciding && (
        <BulkDecision
          {...deciding}
          onCancel={() => setDeciding(null)}
          onDone={() => {
            setDeciding(null);
            clear();
            moveFocus(LIST_ID);
          }}
        />
      )}
    </Page>
  );
}

/** The next one down that waits for a person, or else the nearest above. */
function nextOpen(
  rows: readonly Schemas["ProposalSummary"][],
  shownId: string | undefined,
): string | undefined {
  const at = rows.findIndex(({ id }) => id === shownId);
  const others = [...rows.slice(at + 1), ...rows.slice(0, Math.max(0, at)).reverse()];
  return others.find(({ status }) => status === "ready" || status === "needs_review")?.id;
}

/** On a phone the list comes back in place of the request, so the focus returns to its row. */
function useFocusOnReturn(id: string | undefined, isPhone: boolean): void {
  const last = useRef(id);
  useEffect(() => {
    if (!id && last.current && isPhone) moveFocus(rowId(last.current));
    last.current = id;
  }, [id, isPhone]);
}
