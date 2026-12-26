import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { CALLS_KEY } from "../calls/queries.ts";

/** Whether the business has had any call at all, whatever the filters. */
export const hasEverCalledQuery = queryOptions({
  queryKey: [...CALLS_KEY, "any"],
  queryFn: ({ signal }) =>
    api("get", "/api/v1/calls", { query: { limit: 1, outcome: "attempted" }, signal }),
  select: ({ items }) => items.length > 0,
});
