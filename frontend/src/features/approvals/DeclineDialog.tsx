import { useState } from "react";
import { api } from "../../api/client.ts";
import { TextField } from "../../components/Field.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { ProposalActionProps } from "./ProposalActions.tsx";
import { ProposalDialog } from "./ProposalDialog.tsx";
import { useProposalChange } from "./useProposalChange.ts";

const { approvals } = strings;

export function DeclineDialog({ proposal, onClose, onReload }: ProposalActionProps) {
  const { id, version, action } = proposal;
  const [reason, setReason] = useState("");
  const decline = useProposalChange({
    id,
    send: () =>
      api("post", "/api/v1/proposals/{proposal_id}/decline", {
        path: { proposal_id: id },
        body: { version, reason },
      }),
    onClose,
    onReload,
  });
  return (
    <ProposalDialog
      title={approvals.declineTitle(humanise(action))}
      confirm={approvals.decline}
      change={decline}
      onClose={onClose}
    >
      <TextField
        label={approvals.reason}
        hint={approvals.declineHint}
        maxLength={500}
        required
        value={reason}
        onChange={setReason}
      />
    </ProposalDialog>
  );
}
