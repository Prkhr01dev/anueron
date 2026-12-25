import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import type { JsonObject } from "../../json.ts";

/** The heading that takes the focus once a decision has been made. */
export const DECISION_ID = "decision";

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

/** The schema can only say "an object": its form belongs to the action. */
export function payloadOf(proposal: Schemas["ProposalDetail"]): JsonObject {
  return proposal.payload as JsonObject;
}

export function originalPayloadOf(proposal: Schemas["ProposalDetail"]): JsonObject {
  return proposal.original_payload as JsonObject;
}
