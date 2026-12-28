import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { urlOf } from "../../api/client.ts";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { Page } from "../../components/Page.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { NotificationList } from "../notifications/NotificationList.tsx";
import { BillCard } from "./BillCard.tsx";
import { OrderLines } from "./OrderLines.tsx";
import { OrderProgress } from "./OrderProgress.tsx";
import { ORDER_ID, orderQuery } from "./queries.ts";
import { DueTag, StageTag } from "./tags.tsx";

const { orders } = strings;
/** More than this and the lines below say it better. */
const MOST_ITEMS = 3;

type Order = Schemas["OrderDetail"];

/** One order: who, what and by when, what comes next, who was told, and the words behind it. */
export function OrderPage({ id }: { id: string }) {
  const query = useQuery(orderQuery(id));
  return (
    <Page title={orders.order} back={{ href: "/orders", label: orders.title }}>
      <QueryView
        query={query}
        missing={{ name: orders.order, list: { href: "/orders", label: orders.title } }}
      >
        {(order) => <OrderView order={order} />}
      </QueryView>
    </Page>
  );
}

function OrderView({ order }: { order: Order }) {
  return (
    <>
      <div className="order-head">
        <div className="tags">
          <StageTag stage={order.stage} />
          <DueTag order={order} />
        </div>
        <h2 className="sentence" id={ORDER_ID} tabIndex={-1}>
          <PlainText text={order.contact_name} />
          {orders.sentence.ordered}
          {itemsOf(order)}
          {order.needed_by && orders.sentence.by(order.needed_by)}
        </h2>
      </div>
      <OrderProgress order={order} />
      <BillCard order={order} />
      <div className="two-columns">
        <Section title={orders.ordered}>
          <OrderLines order={order} />
        </Section>
        <div className="column">
          <Section title={orders.told}>
            <NotificationList notifications={order.notifications} />
          </Section>
          <Section title={orders.related}>
            <Related order={order} />
          </Section>
        </div>
      </div>
    </>
  );
}

function itemsOf({ lines }: Order): string {
  if (lines.length > MOST_ITEMS) return orders.sentence.items(lines.length);
  const items = lines.map((line) => orders.item(line.product_name, line.quantity, line.unit));
  const last = items.pop() ?? "";
  return items.length > 0 ? items.join(", ") + orders.sentence.and + last : last;
}

function Related({ order: { proposal_id, call_id, contact_id } }: { order: Order }) {
  const links: [IconName, string, string][] = [
    ["approvals", orders.toApproval, href("/approvals/:id", { id: proposal_id })],
    ["calls", orders.toCall, href("/calls/:id", { id: call_id })],
  ];
  if (contact_id) {
    links.push(
      ["contacts", orders.toContact, urlOf("/contacts", { query: { id: contact_id } })],
      ["orders", orders.toOrders, urlOf("/orders", { query: { contact: contact_id } })],
    );
  }
  return (
    <ul className="items">
      {links.map(([icon, label, to]) => (
        <li key={label}>
          <Link className="item" href={to}>
            <Icon name={icon} />
            <span className="item-main">{label}</span>
            <Icon name="right" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
