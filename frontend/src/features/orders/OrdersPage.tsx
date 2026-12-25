import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { useSearchParam } from "../../app/router.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { formatDateTime } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { MessageStatusTag } from "../notifications/MessageStatusTag.tsx";
import { OrderDetails } from "./OrderDetails.tsx";
import { ORDERS_KEY } from "./queries.ts";

type Order = Schemas["OrderDetail"];

const { orders, notifications } = strings;

const COLUMNS: readonly Column<Order>[] = [
  { key: "contact", header: orders.contact, cell: nameOf, phone: "title" },
  { key: "items", header: orders.lines, cell: itemsOf, phone: "detail" },
  {
    key: "approved",
    header: orders.approvedAt,
    cell: ({ created_at }) => <span className="no-wrap">{formatDateTime(created_at)}</span>,
    phone: "detail",
  },
  {
    key: "messages",
    header: orders.messages,
    phone: "status",
    cell: (order) => (
      <span className="tags">
        {[...new Set(order.notifications.map(({ status }) => status))].map((status) => (
          <MessageStatusTag key={status} status={status} />
        ))}
      </span>
    ),
  },
];

export function OrdersPage() {
  // Not in the address: a search can hold a person's name.
  const [q, setQ] = useState("");
  const [dateParam, setDate] = useSearchParam("date");
  const [statusParam, setStatus] = useSearchParam("message");
  const [open, setOpen] = useState<Order | null>(null);
  const date = dayFrom(dateParam) ?? "";
  const status = knownKey(notifications.statuses, statusParam);
  const query = usePages({
    queryKey: [...ORDERS_KEY, "list", { q, date, status }],
    load: (cursor, signal) =>
      api("get", "/api/v1/orders", {
        query: {
          ...cursor,
          ...(q && { q }),
          ...(date && { date }),
          ...(status && { message_status: status }),
        },
        signal,
      }),
  });
  const isFiltered = q !== "" || date !== "" || status !== null;
  return (
    <Page title={orders.title} intro={orders.intro}>
      <div className="list-controls">
        <Segmented
          label={orders.show}
          options={orders.tabs}
          value={status ?? ""}
          onChange={setStatus}
        />
        <Toolbar
          search={{ label: orders.search, value: q, onChange: setQ }}
          filters={[
            { key: "date", label: orders.day, value: date, onChange: setDate, type: "date" },
            {
              key: "status",
              label: orders.messages,
              value: status ?? "",
              onChange: setStatus,
              options: optionsFrom(notifications.statuses),
            },
          ]}
        />
      </div>
      <DataTable
        label={orders.title}
        columns={COLUMNS}
        query={query}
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

function nameOf({ contact_name }: Order): string {
  return contact_name ?? orders.unknownContact;
}

function itemsOf({ lines }: Order): string {
  return lines
    .map(({ product_name, quantity, unit }) => orders.item(product_name, quantity, unit))
    .join("; ");
}
