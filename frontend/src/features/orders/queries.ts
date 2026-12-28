import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";

export const ORDERS_KEY = ["orders"] as const;
/** The sentence of an order's page. */
export const ORDER_ID = "order";

export function orderQuery(id: string) {
  return queryOptions({
    queryKey: [...ORDERS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders/{order_id}", { path: { order_id: id }, signal }),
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
