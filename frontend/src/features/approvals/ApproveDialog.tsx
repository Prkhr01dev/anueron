import { api } from "../../api/client.ts";
import { JsonView } from "../../components/JsonView.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Effects, Warnings } from "./Effect.tsx";
import type { ProposalActionProps } from "./ProposalActions.tsx";
import { ProposalDialog } from "./ProposalDialog.tsx";
import { payloadOf } from "./queries.ts";
import { useProposalChange } from "./useProposalChange.ts";

const { approvals } = strings;

/** The one deliberate step: it repeats what will be saved, for exactly this version. */
export function ApproveDialog({ proposal, onClose, onReload }: ProposalActionProps) {
  const { id, version, action } = proposal;
  const approve = useProposalChange({
    id,
    send: () =>
      api("post", "/api/v1/proposals/{proposal_id}/approve", {
        path: { proposal_id: id },
        body: { version },
      }),
    onClose,
    onReload,
  });
  return (
    <ProposalDialog
      title={approvals.approveTitle(humanise(action))}
      confirm={approvals.confirmApprove}
      change={approve}
      onClose={onClose}
    >
      <p>
        {approvals.approveCheck} <span className="muted">{approvals.versionShown(version)}.</span>
      </p>
      <JsonView value={payloadOf(proposal)} />
      <Effects proposal={proposal} />
      <Warnings proposal={proposal} />
    </ProposalDialog>
  );
}
