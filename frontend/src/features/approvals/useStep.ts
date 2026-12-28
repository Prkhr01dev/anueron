import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useEffectEvent, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { announce } from "../../app/announce.ts";
import { useKeys } from "../../app/useKeys.ts";
import { useUser } from "../../app/user.ts";
import { refuse } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { mayDecide, shortText } from "./bulk.ts";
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

interface StepOptions {
  /** It could not be brought up to date, so nobody may approve it. */
  isOld: boolean;
  onStep: (isOpen: boolean) => void;
  onBegin: (kind: StepKind, from: Proposal) => void;
}

/** At most one step at a time. It ends by itself once it can no longer be done. */
export function useStep(proposal: Proposal, { isOld, onStep, onBegin }: StepOptions) {
  const { role } = useUser();
  const client = useQueryClient();
  const [open, setOpen] = useState<Step | null>(null);
  const short = shortText(proposal);
  const isBlocked = open?.kind === "approve" && short !== null;
  const step = proposal.decision || isBlocked ? null : open;
  const endBlocked = useEffectEvent(end);
  useEffect(() => {
    if (isBlocked) endBlocked();
  }, [isBlocked]);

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
    onBegin(kind, from);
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
  function approve(): void {
    const { approvals } = strings;
    if (proposal.status === "needs_review") refuse(approvals.setFirst);
    else if (short) announce(approvals.short.blocked(short));
    else if (isOld) announce(approvals.maybeOld);
    else begin("approve", proposal);
  }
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
