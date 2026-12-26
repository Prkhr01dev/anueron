import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

export const CALLS_KEY = ["calls"] as const;

export function callQuery(id: string) {
  return queryOptions({
    queryKey: [...CALLS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls/{call_id}", { path: { call_id: id }, signal }),
  });
}

/** Whether a call can start in this browser. Asked again on each visit, as an operator decides it. */
export const browserCallsQuery = queryOptions({
  queryKey: ["browser-calls"],
  queryFn: ({ signal }) => api("get", "/api/v1/browser-calls", { signal }),
  staleTime: 0,
});

/** Who was on the phone, as far as we know. */
export function callerOf({
  contact_name,
  source,
}: Pick<Schemas["CallSummary"], "contact_name" | "source">): string {
  const { sources, unknownCaller } = strings.calls;
  return contact_name ?? (source === "browser" ? sources.browser : unknownCaller);
}
