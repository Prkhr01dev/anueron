import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

/** The heading that takes the focus once a decision has been made. */
export const DECISION_ID = "decision";

/** The part of the page that shows one request. It takes the focus after a change. */
export const REQUEST_ID = "request";

export const PROPOSALS_KEY = ["proposals"] as const;

const COUNT_REFRESH_MS = 30_000;

/** How many wait for a person, on every screen. */
export const openCountQuery = queryOptions({
  queryKey: [...PROPOSALS_KEY, "open"],
  queryFn: ({ signal }) => api("get", "/api/v1/proposals/open", { signal }),
  refetchInterval: COUNT_REFRESH_MS,
});

export function proposalQuery(id: string) {
  return queryOptions({
    queryKey: [...PROPOSALS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals/{proposal_id}", { path: { proposal_id: id }, signal }),
  });
}
