import { useState, type ComponentType } from "react";
import type { Schemas } from "../../api/client.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { ApproveDialog } from "./ApproveDialog.tsx";
import { DeclineDialog } from "./DeclineDialog.tsx";
import { EditDialog } from "./EditDialog.tsx";

const { approvals } = strings;

export interface ProposalActionProps {
  proposal: Schemas["ProposalDetail"];
  onClose: () => void;
  /** Opens the same dialog again, for the version that is current now. */
  onReload: (current: Schemas["ProposalDetail"]) => void;
}

interface OpenDialog {
  Dialog: ComponentType<ProposalActionProps>;
  /** As it was when the dialog opened. A refresh behind it must not change what is sent. */
  proposal: Schemas["ProposalDetail"];
}

export function ProposalActions({ proposal }: { proposal: Schemas["ProposalDetail"] }) {
  const { role } = useUser();
  const [open, setOpen] = useState<OpenDialog | null>(null);
  const needsReview = proposal.status === "needs_review";
  const mayDecide = role === "owner" || proposal.approver === "manager";

  function button(label: string, Dialog: OpenDialog["Dialog"], isMain: boolean) {
    return (
      <Button look={isMain ? "dark" : "quiet"} onClick={() => setOpen({ Dialog, proposal })}>
        {label}
      </Button>
    );
  }

  return (
    <div className="stack">
      {needsReview && <Notice>{approvals.needsReview}</Notice>}
      {!mayDecide && <Notice>{approvals.ownerOnly}</Notice>}
      <div className="actions">
        {mayDecide && !needsReview && button(approvals.approve, ApproveDialog, true)}
        {button(approvals.edit, EditDialog, needsReview)}
        {mayDecide && button(approvals.decline, DeclineDialog, false)}
      </div>
      {open && (
        <open.Dialog
          key={open.proposal.version}
          proposal={open.proposal}
          onClose={() => setOpen(null)}
          onReload={(current) => setOpen({ ...open, proposal: current })}
        />
      )}
    </div>
  );
}
