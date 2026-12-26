import { keepPreviousData, queryOptions } from "@tanstack/react-query";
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

/** Whoever comes next in a run that is called in the browser, on whichever page they are. */
export function nextPersonQuery({ id, source, state, counts }: Schemas["RunSummary"]) {
  return queryOptions({
    // The run is refreshed anyway. Nobody becomes the next one without a change in its counts.
    queryKey: [...RUNS_KEY, "next", id, counts],
    queryFn: ({ signal }) => findNext(id, signal),
    enabled: source === "browser" && state === "live",
    placeholderData: keepPreviousData,
  });
}

async function findNext(id: string, signal: AbortSignal): Promise<Schemas["PersonInRun"] | null> {
  let before: string | null = null;
  do {
    const query: { limit: number; before: string | null } = { limit: 100, before };
    const page = await api("get", "/api/v1/runs/{run_id}/people", {
      path: { run_id: id },
      query,
      signal,
    });
    const next = page.items.find(({ can_call }) => can_call);
    if (next) return next;
    before = page.next_before;
  } while (before);
  return null;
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
