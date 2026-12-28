import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { productNamesQuery } from "../../app/references.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { clearAll, hasAtMost, noMatch } from "../../components/emptyList.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { optionsFrom, Toolbar, type Filter } from "../../components/Toolbar.tsx";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { todayInIndia } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { dayName } from "../approvals/days.ts";
import { MessageStatusTag } from "../notifications/MessageStatusTag.tsx";
import { playbooksQuery } from "../playbooks/queries.ts";
import { missingIn } from "./dispatch.ts";
import { DispatchDialog } from "./DispatchDialog.tsx";
import { byDueDay, dueGroupOf } from "./due.ts";
import { itemsOf } from "./items.ts";
import { openOrdersQuery, ORDERS_KEY } from "./queries.ts";
import { DueTag, StageTag } from "./tags.tsx";
import { useStageChange } from "./useStageChange.ts";

type Order = Schemas["OrderDetail"];
type View = keyof typeof orders.views;

const { calls, orders, notifications, playbooks, references } = strings;

const STAGE: Column<Order> = {
  key: "stage",
  header: orders.stage,
  cell: StageTag,
  phone: "status",
};

const COLUMNS: readonly Column<Order>[] = [
  { key: "contact", header: orders.contact, cell: nameOf, phone: "title" },
  { key: "items", header: orders.lines, cell: itemsOf, phone: "detail" },
  {
    key: "needed",
    header: orders.needed,
    cell: (order) => <DueTag order={order} />,
    phone: "detail",
  },
  STAGE,
  {
    key: "missing",
    header: orders.missing.title,
    cell: Missing,
    phone: "detail",
    hasValue: (order) => missingIn(order) !== null,
  },
  { key: "messages", header: orders.messages, cell: (order) => <Messages {...order} /> },
];

const VIEWS = Object.keys(orders.views) as View[];
/** The other views are one stage each. */
const WITH_STAGE: readonly View[] = ["late", "today", "all"];
/** Where the work comes first. The rest is a record, newest first. */
const BY_DUE_DAY: readonly View[] = ["to_prepare", "ready", "late", "today"];
const LIST_ID = "orders";
/** What the server is asked for in each view. */
const ASKED: Record<View, { stage?: Order["stage"]; due?: Schemas["OrderDue"] }> = {
  to_prepare: { stage: "to_prepare" },
  ready: { stage: "ready" },
  late: { due: "late" },
  today: { due: "today" },
  handed_over: { stage: "handed_over" },
  all: {},
};
const NEXT = {
  to_prepare: ["ready", "handed_over"],
  ready: ["handed_over"],
  handed_over: [],
} as const satisfies Record<Order["stage"], readonly Order["stage"][]>;

function Missing(order: Order) {
  const missing = missingIn(order);
  if (!missing) return null;
  return (
    <span className="faint no-wrap">
      <span className="phone-only">{orders.missing.before}</span> {missing}
    </span>
  );
}

function Messages({ notifications: sent }: Order) {
  if (sent.length === 0) return <span className="faint">{orders.noMessage}</span>;
  return (
    <span className="tags">
      {[...new Set(sent.map(({ status }) => status))].map((status) => (
        <MessageStatusTag key={status} status={status} />
      ))}
    </span>
  );
}

function dayOf({ created_at }: Order): string {
  return orders.approvedOn(dayName(todayInIndia(new Date(created_at))));
}

export function OrdersPage() {
  // Not in the address: a search can hold a person's name.
  const [q, setQ] = useState("");
  const [dateParam, setDate] = useSearchParam("date");
  const [statusParam, setStatus] = useSearchParam("message");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const [directionParam, setDirection] = useSearchParam("direction");
  const [product, setProduct] = useSearchParam("product");
  const [contact, setContact] = useSearchParam("contact");
  const linked = useLinkedDays();
  const { data: known = [] } = useQuery(playbooksQuery);
  const productName = useProductName(product);
  const { data: counts } = useQuery(openOrdersQuery);
  const change = useStageChange(LIST_ID);
  const [leaving, setLeaving] = useState<Order | null>(null);
  const [wasStale, setWasStale] = useState(false);
  const date = dayFrom(dateParam) ?? "";
  const status = knownKey(notifications.statuses, statusParam);
  const direction = knownKey(calls.directions, directionParam);
  const narrowed = {
    q: q || null,
    date: date || null,
    message_status: status,
    playbook: playbook || null,
    direction,
    product: product || null,
    contact: contact || null,
    ...linked.days,
  };
  const isFiltered = Object.values(narrowed).some((value) => value !== null);
  // A link that asks for certain orders means all of those. Otherwise the work comes first.
  const [first] = useState<View>(isFiltered ? "all" : "to_prepare");
  const [showParam, setShow] = useSearchParam("show");
  const view = knownKey(orders.views, showParam) ?? first;
  const filters = { ...narrowed, ...ASKED[view] };
  const query = usePages({
    queryKey: [...ORDERS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/orders", { query: { ...cursor, ...filters }, signal }),
  });
  // The server sorts by approval, so only a list on one page can be put in another order.
  const isWhole = query.page === 1 && !query.hasNextPage;
  const isByDueDay = BY_DUE_DAY.includes(view) && isWhole;
  const choices: Filter[] = [
    ...linked.filters,
    {
      key: "product",
      type: "fixed",
      label: references.product,
      value: product,
      shown: productName,
      onChange: setProduct,
    },
    {
      key: "contact",
      type: "fixed",
      label: orders.contact,
      value: contact,
      // The address holds only an ID, and every row shows the name.
      shown: orders.oneContact,
      onChange: setContact,
    },
    { key: "date", label: orders.day, value: date, onChange: setDate, type: "date" },
    {
      key: "status",
      label: orders.messages,
      value: status ?? "",
      onChange: setStatus,
      options: optionsFrom(notifications.statuses),
    },
    {
      key: "playbook",
      label: playbooks.filter,
      value: playbook,
      onChange: setPlaybook,
      options: known.map(({ id, name }) => ({ value: id, label: name })),
    },
    {
      key: "direction",
      label: calls.direction,
      value: direction ?? "",
      onChange: setDirection,
      options: optionsFrom(calls.directions),
    },
  ];
  return (
    <Page
      title={orders.title}
      views={
        <Segmented
          look="views"
          label={orders.show}
          options={VIEWS.map((value) => ({
            value,
            label: orders.views[value],
            count: counts && countOf(value, counts),
          }))}
          value={view}
          onChange={setShow}
        />
      }
    >
      {!hasAtMost(0, query, isFiltered) && (
        <Toolbar search={{ label: orders.search, value: q, onChange: setQ }} filters={choices} />
      )}
      {change.isStale || wasStale ? (
        <Notice tone="attention">{orders.changedMeanwhile}</Notice>
      ) : (
        <ErrorNotice error={change.error} />
      )}
      {!isFiltered && view !== "late" && counts !== undefined && counts.late > 0 && (
        <Notice tone="attention">
          <p>
            <strong>{orders.areLate(counts.late)}</strong>
          </p>
          <Link className="text-link" href="/orders?show=late">
            {orders.showLate}
          </Link>
        </Notice>
      )}
      <div id={LIST_ID} tabIndex={-1}>
        <DataTable
          label={orders.title}
          columns={WITH_STAGE.includes(view) ? COLUMNS : COLUMNS.filter((each) => each !== STAGE)}
          query={isByDueDay ? { ...query, data: query.data && byDueDay(query.data) } : query}
          groupOf={isByDueDay ? (order) => dueGroupOf(order) : dayOf}
          empty={
            isFiltered
              ? noMatch(orders.noMatch, LIST_ID, () => {
                  setQ("");
                  clearAll(choices);
                })
              : { icon: "orders", title: orders.empty[view], text: orders.emptyHint }
          }
          rowName={nameOf}
          rowHref={({ id }) => href("/orders/:id", { id })}
          menu={(order) => [
            ...NEXT[order.stage].map((stage) => ({
              label: orders.mark[stage],
              icon: "check" as const,
              onSelect: () => {
                setWasStale(false);
                if (stage === "handed_over") setLeaving(order);
                else change.submit({ order, stage });
              },
            })),
            ...order.bills.slice(-1).map(({ id }) => ({
              label: orders.openBill,
              icon: "file" as const,
              href: href("/bills/:id", { id }),
            })),
            {
              label: orders.approval,
              icon: "approvals",
              href: href("/approvals/:id", { id: order.proposal_id }),
            },
          ]}
        />
      </div>
      {leaving && (
        <DispatchDialog
          order={leaving}
          focusId={LIST_ID}
          onStale={() => setWasStale(true)}
          onClose={() => setLeaving(null)}
        />
      )}
    </Page>
  );
}

/** Only for what still has to be done: nobody needs the number of all orders. */
function countOf(view: View, counts: Schemas["OpenOrders"]): number | undefined {
  if (view === "handed_over" || view === "all") return undefined;
  return view === "today" ? counts.due_today : counts[view];
}

/** The address holds only an ID. */
function useProductName(id: string): string {
  const { data = [] } = useQuery({ ...productNamesQuery, enabled: id !== "" });
  return data.find(({ value }) => value === id)?.label ?? id;
}

function nameOf({ contact_name }: Order): string {
  return contact_name;
}
