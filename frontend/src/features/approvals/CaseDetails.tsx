import type { Schemas } from "../../api/client.ts";
import { Facts } from "../../components/Facts.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { CardPart } from "../../components/Section.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CapturedValues } from "../evidence/CapturedValues.tsx";
import { EditHistory } from "./EditHistory.tsx";
import { isNotSold } from "./lines.ts";
import { payloadOf } from "./payload.ts";
import { DECISION_ID } from "./queries.ts";

const { approvals } = strings;

interface CaseDetailsProps {
  proposal: Schemas["ProposalDetail"];
  /** The IDs of the values that the request itself shows already. */
  shown: readonly string[];
}

/** Everything else that is known, after what the decision is about. */
export function CaseDetails({ proposal, shown }: CaseDetailsProps) {
  const { action, call_id, decision, edits, values } = proposal;
  const others = values.filter(({ id, status }) => !shown.includes(id) && status !== "not_stated");
  const notSold = others.filter(isNotSold);
  const alsoSaid = others.filter((value) => !isNotSold(value));
  return (
    <>
      {notSold.length > 0 && (
        <CardPart title={approvals.notSold}>
          <CapturedValues callId={call_id} values={notSold} />
        </CardPart>
      )}
      {/* The sentence has no words for an action that this page does not know. */}
      {!Object.hasOwn(approvals.actions, action) && (
        <CardPart title={approvals.details}>
          <JsonView value={payloadOf(proposal)} />
        </CardPart>
      )}
      {decision && (
        <CardPart title={approvals.decision} headingId={DECISION_ID}>
          <Facts
            facts={{
              [approvals.decision]: approvals.statuses[decision.decision],
              [approvals.versionLabel]: decision.proposal_version,
              [approvals.decidedBy]: decision.decided_by,
              [approvals.decidedAt]: formatDateTime(decision.created_at),
              [approvals.reason]: decision.reason,
            }}
          />
        </CardPart>
      )}
      {alsoSaid.length > 0 && (
        <CardPart title={approvals.alsoSaid}>
          <CapturedValues callId={call_id} values={alsoSaid} />
        </CardPart>
      )}
      {edits.length > 0 && (
        <CardPart title={approvals.history}>
          <EditHistory edits={edits} />
        </CardPart>
      )}
    </>
  );
}
