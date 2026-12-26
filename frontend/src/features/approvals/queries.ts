import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

/** The heading that takes the focus once a decision has been made. */
export const DECISION_ID = "decision";

/** The part of the page that shows one request. It takes the focus after a change. */
export const REQUEST_ID = "request";

export const PROPOSALS_KEY = ["proposals"] as const;
const DETAIL = "detail";
const NEWEST_KEY = [...PROPOSALS_KEY, "bell"] as const;

const COUNT_REFRESH_MS = 30_000;

/** How many wait for a person, on every screen. */
export const openCountQuery = queryOptions({
  queryKey: [...PROPOSALS_KEY, "open"],
  queryFn: ({ signal }) => api("get", "/api/v1/proposals/open", { signal }),
  refetchInterval: COUNT_REFRESH_MS,
});

/** How many the bell looks at. More than this count as "20+". */
const NEWEST = 20;
/** Shorter than the count's, because this is how a person learns of a new request. */
const NEWEST_REFRESH_MS = 15_000;

/** The newest that wait for a person, for the bell. Browsers slow this down in a hidden tab. */
export function newestOpenQuery(refreshesWhenHidden: boolean) {
  return queryOptions({
    queryKey: NEWEST_KEY,
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals", { query: { is_open: true, limit: NEWEST }, signal }),
    refetchInterval: NEWEST_REFRESH_MS,
    refetchIntervalInBackground: refreshesWhenHidden,
  });
}

/**
 * Once the bell found a new request, the lists and counts on the page are out of date. An opened
 * request is left alone, because somebody may be working on it.
 */
export function refreshLists(client: QueryClient): void {
  const kept: readonly unknown[] = [NEWEST_KEY[1], DETAIL];
  void client.invalidateQueries({
    queryKey: PROPOSALS_KEY,
    predicate: ({ queryKey }) => !kept.includes(queryKey[1]),
  });
}

export function proposalQuery(id: string) {
  return queryOptions({
    queryKey: [...PROPOSALS_KEY, DETAIL, id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals/{proposal_id}", { path: { proposal_id: id }, signal }),
  });
}
