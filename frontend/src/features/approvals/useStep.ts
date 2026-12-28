import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useKeys } from "../../app/useKeys.ts";
import { useUser } from "../../app/user.ts";
import { refuse } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { mayDecide } from "./bulk.ts";
import type { StepKind } from "./DecisionBar.tsx";
import { addressOf, draftsOf, linesOf, type Draft } from "./lines.ts";
import { payloadOf } from "./payload.ts";
import { changeKey } from "./queries.ts";

type Proposal = Schemas["ProposalDetail"];

export interface Step {
  kind: StepKind;
  /** As it was when the step began: that is what is shown and sent, whatever a refresh brings. */
  proposal: Proposal;
  drafts: readonly Draft[];
  address: string;
  hasChanged: boolean;
  /** Saving was tried with a line that cannot be sent. */
  isMarked: boolean;
}

/** At most one step at a time. It ends by itself once somebody has decided. */
export function useStep(proposal: Proposal, onStep: (isOpen: boolean) => void) {
  const { role } = useUser();
  const client = useQueryClient();
  const [open, setOpen] = useState<Step | null>(null);
  const step = proposal.decision ? null : open;

  function begin(kind: StepKind, from: Proposal): void {
    const found = linesOf(from);
    const drafts = found ? draftsOf(found) : [];
    setOpen({
      kind,
      proposal: from,
      drafts,
      address: addressOf(payloadOf(from)),
      hasChanged: false,
      isMarked: false,
    });
    onStep(true);
  }

  function end(): void {
    setOpen(null);
    onStep(false);
  }

  /** Not while the step is being sent: its form is what shows how that ended. */
  function cancel(): void {
    if (client.isMutating({ mutationKey: changeKey(proposal.id) }) === 0) end();
  }

  const canDecide = mayDecide(role, proposal);
  const approve =
    proposal.status === "needs_review"
      ? () => refuse(strings.approvals.setFirst)
      : () => begin("approve", proposal);
  useKeys({
    ...(step && { Escape: cancel }),
    ...(!step && !proposal.decision && { e: () => begin("edit", proposal) }),
    ...(!step &&
      !proposal.decision &&
      canDecide && { a: approve, d: () => begin("decline", proposal) }),
  });
  return {
    step,
    begin,
    cancel,
    end,
    change: (values: Partial<Step>) => setOpen((current) => current && { ...current, ...values }),
  };
}
