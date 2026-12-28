import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { JsonEditor } from "../../components/JsonEditor.tsx";
import { Notice } from "../../components/Notice.tsx";
import { formatCount, humanise } from "../../format.ts";
import { isJsonObject, shapeOf, type Json, type JsonObject } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { payloadFrom, problemsOf, type AmountKey, type Draft } from "./lines.ts";
import { originalPayloadOf, payloadOf } from "./payload.ts";
import { StepForm } from "./StepForm.tsx";
import { useProposalChange } from "./useProposalChange.ts";

const { approvals } = strings;

type Proposal = Schemas["ProposalDetail"];

interface StepProps {
  /** As it was when the step began. A refresh behind it must not change what is sent. */
  proposal: Proposal;
  onSaved: (saved: Proposal) => void;
  onReload: (current: Proposal) => void;
  onCancel: () => void;
}

/** The one deliberate step, for exactly the version that is shown above it. */
export function ApproveStep({ proposal, isOld, onCancel, ...on }: StepProps & { isOld: boolean }) {
  const { id, version, action, preview } = proposal;
  const approve = useProposalChange({
    id,
    send: () =>
      api("post", "/api/v1/proposals/{proposal_id}/approve", {
        path: { proposal_id: id },
        body: { version },
      }),
    ...on,
  });
  const words = Object.hasOwn(approvals.actions, action) ? approvals.actions[action] : undefined;
  return (
    <StepForm confirm={approvals.confirmApprove} change={approve} isOld={isOld} onCancel={onCancel}>
      <p>
        <strong>
          {words?.ask ?? approvals.approveOther(humanise(action))} {effectText(preview)}
        </strong>{" "}
        <span className="muted">{approvals.cannotUndo}</span>
      </p>
    </StepForm>
  );
}

function effectText(preview: Proposal["preview"]): string {
  const [only, ...others] = preview?.effects ?? [];
  if (!only) return "";
  if (others.length > 0) return approvals.stockOfMany(others.length + 1);
  return approvals.stockGoes(only.label, formatCount(only.before), formatCount(only.after));
}

export function DeclineStep({ proposal, onCancel, ...on }: StepProps) {
  const { id, version } = proposal;
  const [reason, setReason] = useState("");
  const decline = useProposalChange({
    id,
    send: () =>
      api("post", "/api/v1/proposals/{proposal_id}/decline", {
        path: { proposal_id: id },
        body: { version, reason },
      }),
    ...on,
  });
  return (
    <StepForm confirm={approvals.decline} change={decline} hasField onCancel={onCancel}>
      <input
        type="text"
        aria-label={approvals.declineReason}
        placeholder={approvals.declineHint}
        maxLength={500}
        required
        autoFocus
        autoComplete="off"
        value={reason}
        onChange={({ target }) => setReason(target.value)}
      />
    </StepForm>
  );
}

interface EditLinesStepProps extends StepProps {
  drafts: readonly Draft[];
  amountKey: AmountKey;
  address: string;
  /** Whether the lines that cannot be sent are marked. */
  isMarked: boolean;
  onMark: () => void;
}

/** The inputs are in the lines above. This saves them. */
export function EditLinesStep(props: EditLinesStepProps) {
  const { drafts, amountKey, address, isMarked, onMark, onCancel, ...step } = props;
  const edit = useEdit(step, () => payloadFrom(drafts, amountKey, address));
  const isEmpty = drafts.length === 0;
  const isWrong = isEmpty || problemsOf(drafts, amountKey).size > 0;
  return (
    <StepForm
      confirm={approvals.save}
      change={edit}
      hasField
      onSubmit={isWrong ? onMark : () => edit.submit()}
      onCancel={onCancel}
    >
      {isMarked && isWrong ? (
        <Notice tone="danger">{approvals.problems[isEmpty ? "none" : "fix"]}</Notice>
      ) : (
        <p>{approvals.editIntro}</p>
      )}
    </StepForm>
  );
}

/** For actions that are not about products. The server knows the real rules. */
export function EditPayloadStep({ onCancel, ...step }: StepProps) {
  const { proposal } = step;
  const [payload, setPayload] = useState<Json>(payloadOf(proposal));
  const edit = useEdit(step, () => (isJsonObject(payload) ? payload : {}));
  return (
    <StepForm confirm={approvals.save} change={edit} onCancel={onCancel}>
      <div className="stack">
        <JsonEditor
          name={proposal.action}
          shape={shapeOf([payloadOf(proposal), originalPayloadOf(proposal)])}
          value={payload}
          onChange={setPayload}
        />
        <p>{approvals.editIntro}</p>
      </div>
    </StepForm>
  );
}

function useEdit(
  { proposal: { id, version }, ...on }: Omit<StepProps, "onCancel">,
  read: () => JsonObject,
) {
  return useProposalChange({
    id,
    send: () =>
      api("put", "/api/v1/proposals/{proposal_id}", {
        path: { proposal_id: id },
        body: { version, payload: read() },
      }),
    ...on,
  });
}
