import type { Schemas } from "../../api/client.ts";
import type { JsonObject } from "../../json.ts";

/** The schema can only say "an object": its form belongs to the action. */
export function payloadOf(proposal: Pick<Schemas["ProposalDetail"], "payload">): JsonObject {
  return proposal.payload as JsonObject;
}

export function originalPayloadOf(
  proposal: Pick<Schemas["ProposalDetail"], "original_payload">,
): JsonObject {
  return proposal.original_payload as JsonObject;
}
