import { useQuery } from "@tanstack/react-query";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { strings } from "../../strings/index.ts";
import { OrderDetails } from "./OrderDetails.tsx";
import { orderQuery } from "./queries.ts";

const { orders } = strings;

export function OrderPage({ id }: { id: string }) {
  const query = useQuery(orderQuery(id));
  return (
    <Page
      title={orders.order}
      intro={query.data?.contact_name ?? undefined}
      back={{ href: "/orders", label: orders.title }}
    >
      <QueryView query={query}>
        {(order) => (
          <div className="card narrow">
            <OrderDetails order={order} />
          </div>
        )}
      </QueryView>
    </Page>
  );
}
