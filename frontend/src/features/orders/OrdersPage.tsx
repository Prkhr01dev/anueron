import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { productNamesQuery } from "../../app/references.ts";
import { useSearchParam } from "../../app/router.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { formatTime, todayInIndia } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { dayName } from "../approvals/days.ts";
import { MessageStatusTag } from "../notifications/MessageStatusTag.tsx";
import { playbooksQuery } from "../playbooks/queries.ts";
import { OrderDetails } from "./OrderDetails.tsx";
import { ORDERS_KEY } from "./queries.ts";

type Order = Schemas["OrderDetail"];

const { calls, orders, notifications, playbooks, references } = strings;

const COLUMNS: readonly Column<Order>[] = [
  { key: "contact", header: orders.contact, cell: nameOf, phone: "title" },
  { key: "items", header: orders.lines, cell: itemsOf, phone: "detail" },
  {
    key: "approved",
    header: orders.approvedAt,
    cell: ({ created_at }) => <span className="no-wrap">{formatTime(created_at)}</span>,
    phone: "detail",
  },
  {
    key: "messages",
    header: orders.messages,
    phone: "status",
    cell: (order) => <Messages {...order} />,
  },
];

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
  return dayName(todayInIndia(new Date(created_at)));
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
  const [open, setOpen] = useState<Order | null>(null);
  const date = dayFrom(dateParam) ?? "";
  const status = knownKey(notifications.statuses, statusParam);
  const direction = knownKey(calls.directions, directionParam);
  const filters = {
    q: q || null,
    date: date || null,
    message_status: status,
    playbook: playbook || null,
    direction,
    product: product || null,
    contact: contact || null,
    ...linked.days,
  };
  const query = usePages({
    queryKey: [...ORDERS_KEY, "list", filters],
    load: (cursor, signal) =>
      api("get", "/api/v1/orders", { query: { ...cursor, ...filters }, signal }),
  });
  const isFiltered = Object.values(filters).some((value) => value !== null);
  return (
    <Page
      title={orders.title}
      views={
        <Segmented
          look="views"
          label={orders.show}
          options={orders.tabs}
          value={status ?? ""}
          onChange={setStatus}
        />
      }
    >
      <Toolbar
        search={{ label: orders.search, value: q, onChange: setQ }}
        filters={[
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
        ]}
      />
      <DataTable
        label={orders.title}
        columns={COLUMNS}
        query={query}
        groupOf={dayOf}
        empty={isFiltered ? orders.noMatch : orders.empty}
        rowName={nameOf}
        onOpen={setOpen}
        menu={(order) => [
          { label: orders.view, icon: "eye", onSelect: () => setOpen(order) },
          {
            label: orders.approval,
            icon: "approvals",
            href: href("/approvals/:id", { id: order.proposal_id }),
          },
        ]}
      />
      {open && (
        <Drawer title={nameOf(open)} onClose={() => setOpen(null)}>
          <OrderDetails order={open} />
        </Drawer>
      )}
    </Page>
  );
}

/** The address holds only an ID. */
function useProductName(id: string): string {
  const { data = [] } = useQuery({ ...productNamesQuery, enabled: id !== "" });
  return data.find(({ value }) => value === id)?.label ?? id;
}

function nameOf({ contact_name }: Order): string {
  return contact_name ?? orders.unknownContact;
}

function itemsOf({ lines }: Order): string {
  return lines
    .map(({ product_name, quantity, unit }) => orders.item(product_name, quantity, unit))
    .join("; ");
}
