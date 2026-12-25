import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Page } from "../../components/Page.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { ORDERS_KEY } from "./queries.ts";

const { orders } = strings;

export function OrdersPage() {
  return (
    <Page title={orders.title} intro={orders.intro}>
      <PagedList
        label={orders.title}
        empty={orders.empty}
        queryKey={[...ORDERS_KEY, "list"]}
        load={(cursor, signal) => api("get", "/api/v1/orders", { query: cursor, signal })}
      >
        {(order) => <OrderRow {...order} />}
      </PagedList>
    </Page>
  );
}

function OrderRow({ id, contact_name, created_at, lines }: Schemas["OrderDetail"]) {
  return (
    <Link className="list-row" href={href("/orders/:id", { id })}>
      <span className="list-main">
        <strong>{contact_name ?? orders.unknownContact}</strong>
        <span className="muted">{formatDateTime(created_at)}</span>
      </span>
      <span>{orders.products(lines.length)}</span>
    </Link>
  );
}
