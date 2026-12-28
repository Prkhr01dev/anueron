import { useIsMutating, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { isApiError, isSignedOut } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { announce } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { refuse } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { changeKey, DECISION_ID, proposalQuery, REQUEST_ID } from "./queries.ts";

type Proposal = Schemas["ProposalDetail"];

interface ProposalChange {
  id: string;
  send: () => Promise<Proposal>;
  onSaved: (saved: Proposal) => void;
  /** Starts again from the version that is current now. */
  onReload: (current: Proposal) => void;
}

/** Editing, approving and declining: each sends the version that was on the screen. */
export function useProposalChange({ id, send, onSaved, onReload }: ProposalChange) {
  const client = useQueryClient();
  const query = proposalQuery(id);
  const { queryKey } = query;
  const mutationKey = changeKey(id);
  const isShown = useRef(false);
  useEffect(() => {
    isShown.current = true;
    return () => {
      isShown.current = false;
    };
  }, []);
  const change = useSubmit({
    mutationKey,
    send,
    onSuccess: async (saved) => {
      // An older answer still on its way must not replace this one.
      await client.cancelQueries({ queryKey });
      client.setQueryData(queryKey, saved);
      // An approval can change any other list too.
      void client.invalidateQueries();
      onSaved(saved);
    },
    onError: async (error) => {
      if (isSignedOut(error)) return;
      await client.refetchQueries({ queryKey });
      // It may be decided after all. Then the page shows that instead of the question.
      const decision = client.getQueryData(queryKey)?.decision?.decision;
      const outcome = decision && strings.approvals.statuses[decision];
      if (isShown.current) {
        if (outcome) announce(outcome, DECISION_ID);
        return;
      }
      // Whoever has gone somewhere else cannot see the error in the form.
      refuse(outcome ?? error.message, {
        href: href("/approvals/:id", { id }),
        label: strings.calls.openRequest,
        focusId: REQUEST_ID,
      });
    },
  });
  const loadCurrent = useSubmit({
    mutationKey,
    send: () => client.query({ ...query, staleTime: 0 }),
    onSuccess: onReload,
  });
  const isBusy = useIsMutating({ mutationKey }) > 0;
  return { ...change, isBusy, isStale: isApiError(change.error, "stale_version"), loadCurrent };
}
