import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";

const REFRESH_MS = 30_000;

export type Summary = Schemas["DailySummary"];

/** Without a date, the server answers for today in India. */
export function summaryQuery(date: string | null, playbook: string | null) {
  return queryOptions({
    queryKey: ["summary", { date, playbook }],
    queryFn: ({ signal }) => api("get", "/api/v1/summary", { query: { date, playbook }, signal }),
    // A decision made a moment ago must not still be listed as waiting.
    staleTime: 0,
    // "So far" means that more can come: a call, a transcript or a checked answer.
    refetchInterval: ({ state }) => (state.data?.status === "so_far" ? REFRESH_MS : false),
  });
}
