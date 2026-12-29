import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";

export const ORDERS_KEY = ["orders"] as const;
/** The sentence of an order's page. */
export const ORDER_ID = "order";

const REFRESH_MS = 5_000;
/** The worker or WhatsApp still has something to say about these. */
const MOVING: readonly Schemas["NotificationStatus"][] = ["queued", "sending", "sent"];

/** Messages go out after the approval, so an open page asks until each has arrived or failed. */
export function hasMovingMessage(order: Pick<Schemas["OrderDetail"], "notifications">): boolean {
  return order.notifications.some(({ status }) => MOVING.includes(status));
}

export function orderQuery(id: string) {
  return queryOptions({
    queryKey: [...ORDERS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders/{order_id}", { path: { order_id: id }, signal }),
    refetchInterval: ({ state }) =>
      state.data && hasMovingMessage(state.data) ? REFRESH_MS : false,
  });
}

/** What an approval created. Null when its action creates no order. */
export function orderOfQuery(proposalId: string) {
  return queryOptions({
    queryKey: [...ORDERS_KEY, "of-proposal", proposalId],
    // Without the signal: closing the request would otherwise also end the wait of `orderFrom`.
    queryFn: async () => {
      const query = { proposal: proposalId, limit: 1 };
      const { items } = await api("get", "/api/v1/orders", { query });
      return items[0] ?? null;
    },
  });
}

/** Right after a decision. Not finding it out must not look as if the decision had failed. */
export async function orderFrom(
  client: QueryClient,
  { id, status }: Schemas["ProposalDetail"],
): Promise<Schemas["OrderDetail"] | null> {
  if (status !== "approved") return null;
  return client.query(orderOfQuery(id)).catch(() => null);
}

export const openOrdersQuery = queryOptions({
  queryKey: [...ORDERS_KEY, "open"],
  queryFn: ({ signal }) => api("get", "/api/v1/orders/open", { signal }),
});

/** What the business typed lately about vehicles and people. */
export const suggestionsQuery = queryOptions({
  queryKey: [...ORDERS_KEY, "suggestions"],
  queryFn: ({ signal }) => api("get", "/api/v1/orders/dispatch-suggestions", { signal }),
});

const BILLS_KEY = ["bills"] as const;

export function billQuery(id: string) {
  return queryOptions({
    queryKey: [...BILLS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/bills/{bill_id}", { path: { bill_id: id }, signal }),
  });
}

/** What the newest bill says about the business. */
export const lastSellerQuery = queryOptions({
  queryKey: [...BILLS_KEY, "last-seller"],
  queryFn: ({ signal }) => api("get", "/api/v1/bills/last-seller", { signal }),
});
