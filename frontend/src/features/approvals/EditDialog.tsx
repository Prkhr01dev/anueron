import { useState } from "react";
import { api } from "../../api/client.ts";
import { JsonEditor } from "../../components/JsonEditor.tsx";
import { humanise } from "../../format.ts";
import { isJsonObject, shapeOf, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import type { ProposalActionProps } from "./ProposalActions.tsx";
import { ProposalDialog } from "./ProposalDialog.tsx";
import { originalPayloadOf, payloadOf } from "./queries.ts";
import { useProposalChange } from "./useProposalChange.ts";

const { approvals } = strings;

export function EditDialog({ proposal, onClose, onReload }: ProposalActionProps) {
  const { id, version, action } = proposal;
  const [payload, setPayload] = useState<Json>(payloadOf(proposal));
  const edit = useProposalChange({
    id,
    send: () =>
      api("put", "/api/v1/proposals/{proposal_id}", {
        path: { proposal_id: id },
        body: { version, payload: isJsonObject(payload) ? payload : {} },
      }),
    onClose,
    onReload,
  });
  return (
    <ProposalDialog
      title={approvals.editTitle(humanise(action))}
      confirm={approvals.save}
      change={edit}
      onClose={onClose}
    >
      <p>{approvals.editIntro}</p>
      <JsonEditor
        name={action}
        shape={shapeOf([payloadOf(proposal), originalPayloadOf(proposal)])}
        value={payload}
        onChange={setPayload}
      />
    </ProposalDialog>
  );
}
