import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const ORDERS_KEY = ["orders"] as const;

export function orderQuery(id: string) {
  return queryOptions({
    queryKey: [...ORDERS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders/{order_id}", { path: { order_id: id }, signal }),
  });
}
