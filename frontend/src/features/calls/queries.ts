import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const CALLS_KEY = ["calls"] as const;
export const SHARING = "/api/v1/calls/{call_id}/public-demo";

export function callQuery(id: string) {
  return queryOptions({
    queryKey: [...CALLS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls/{call_id}", { path: { call_id: id }, signal }),
  });
}

/** Whether strangers can see a call, for owners. What decides it changes while a call is read. */
export function sharingQuery(id: string, isUnfinished: boolean) {
  return queryOptions({
    queryKey: [...CALLS_KEY, "public-demo", id, isUnfinished],
    queryFn: ({ signal }) => api("get", SHARING, { path: { call_id: id }, signal }),
  });
}

/** Whether a call can start in this browser. Asked again on each visit, as an operator decides it. */
export const browserCallsQuery = queryOptions({
  queryKey: ["browser-calls"],
  queryFn: ({ signal }) => api("get", "/api/v1/browser-calls", { signal }),
  staleTime: 0,
});
