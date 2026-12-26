import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";

export const RUNS_KEY = ["runs"] as const;

/** While a run is under way, its calls change without anyone touching this page. */
export const REFRESH_MS = 4_000;

export function runQuery(id: string) {
  return queryOptions({
    queryKey: [...RUNS_KEY, "detail", id],
    queryFn: ({ signal }) => api("get", "/api/v1/runs/{run_id}", { path: { run_id: id }, signal }),
    refetchInterval: ({ state }) => (state.data?.state === "live" ? REFRESH_MS : false),
  });
}

export function previewQuery(plan: Schemas["RunPlan"]) {
  return queryOptions({
    queryKey: [...RUNS_KEY, "preview", plan],
    queryFn: ({ signal }) => api("post", "/api/v1/runs/preview", { body: plan, signal }),
    // Consent and the other runs change on their own, so an older answer is no plan.
    staleTime: 0,
    gcTime: 0,
  });
}
