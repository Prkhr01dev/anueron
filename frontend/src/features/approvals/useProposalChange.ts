import { useQueryClient } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { isApiError } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { announce } from "../../app/announce.ts";
import { strings } from "../../strings/index.ts";
import { DECISION_ID, proposalQuery } from "./queries.ts";

type Proposal = Schemas["ProposalDetail"];

interface ProposalChange {
  id: string;
  send: () => Promise<Proposal>;
  onClose: () => void;
  /** Starts again from the version that is current now. */
  onReload: (current: Proposal) => void;
}

/** Editing, approving and declining: each sends the version that was on the screen. */
export function useProposalChange({ id, send, onClose, onReload }: ProposalChange) {
  const client = useQueryClient();
  const query = proposalQuery(id);
  const { queryKey } = query;
  const change = useSubmit({
    send,
    onSuccess: async (saved) => {
      // An older answer still on its way must not replace this one.
      await client.cancelQueries({ queryKey });
      client.setQueryData(queryKey, saved);
      // An approval can change any other list too.
      void client.invalidateQueries();
      onClose();
      announceDecision(saved);
    },
    onError: async () => {
      await client.refetchQueries({ queryKey });
      // It may be decided after all. Then the page shows that instead of this dialog.
      announceDecision(client.getQueryData(queryKey));
    },
  });
  const loadCurrent = useSubmit({
    send: () => client.query({ ...query, staleTime: 0 }),
    onSuccess: onReload,
  });
  return { ...change, isStale: isApiError(change.error, "stale_version"), loadCurrent };
}

function announceDecision(proposal: Proposal | undefined): void {
  const decision = proposal?.decision?.decision;
  if (decision) announce(strings.approvals.decided[decision], DECISION_ID);
}
