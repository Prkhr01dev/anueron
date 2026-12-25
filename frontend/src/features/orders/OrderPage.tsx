import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Facts } from "../../components/Facts.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { NotificationList } from "../notifications/NotificationList.tsx";
import { orderQuery } from "./queries.ts";

const { orders } = strings;

export function OrderPage({ id }: { id: string }) {
  const order = useQuery(orderQuery(id));
  return (
    <Page title={orders.order} back={{ href: "/orders", label: orders.title }}>
      <QueryView query={order}>{(data) => <Order {...data} />}</QueryView>
    </Page>
  );
}

function Order(order: Schemas["OrderDetail"]) {
  const { contact_name, created_at, lines, proposal_id, notifications } = order;
  return (
    <>
      <div className="card">
        <Facts
          facts={{
            [orders.contact]: contact_name ?? orders.unknownContact,
            [orders.createdAt]: formatDateTime(created_at),
          }}
        />
        <Link className="text-link" href={href("/approvals/:id", { id: proposal_id })}>
          {orders.approval}
        </Link>
      </div>
      <Section title={orders.lines}>
        <ul className="rows">
          {lines.map(({ product_id, product_name, quantity, unit }) => (
            <li key={product_id}>
              <div className="split">
                <span>{product_name}</span>
                <strong>{orders.quantity(quantity, unit)}</strong>
              </div>
            </li>
          ))}
        </ul>
      </Section>
      <Section title={strings.notifications.title}>
        <NotificationList notifications={notifications} />
      </Section>
    </>
  );
}
