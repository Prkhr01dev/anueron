import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { strings } from "../../strings/index.ts";
import { mayDecide } from "./bulk.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";

const { approvals } = strings;

export type StepKind = "approve" | "edit" | "decline";

interface DecisionBarProps {
  proposal: Schemas["ProposalDetail"];
  onStart: (kind: StepKind) => void;
}

/** What can be done with an open request. Each button begins a step, and nothing is sent yet. */
export function DecisionBar({ proposal, onStart }: DecisionBarProps) {
  const { role } = useUser();
  const canDecide = mayDecide(role, proposal);
  const needsReview = proposal.status === "needs_review";
  return (
    <div className="decide">
      {canDecide && !needsReview && (
        <Button look="dark" onClick={() => onStart("approve")}>
          {approvals.approve}
          <kbd aria-hidden="true">A</kbd>
        </Button>
      )}
      <Button look={needsReview ? "dark" : "quiet"} onClick={() => onStart("edit")}>
        {needsReview ? approvals.fix : approvals.edit}
        <kbd aria-hidden="true">E</kbd>
      </Button>
      {canDecide && (
        <Button onClick={() => onStart("decline")}>
          {approvals.decline}
          <kbd aria-hidden="true">D</kbd>
        </Button>
      )}
      {!canDecide && <span className="muted">{approvals.ownerOnly}</span>}
      <span className="hints" aria-hidden="true">
        <kbd>J</kbd>
        <kbd>K</kbd> {approvals.keys.move} <kbd>Space</kbd> {approvals.keys.listen}
      </span>
    </div>
  );
}

interface SettledBarProps {
  decision: Schemas["DecisionDetail"];
  nextHref: string | undefined;
}

export function SettledBar({ decision: { decision, decided_by }, nextHref }: SettledBarProps) {
  return (
    <div className="decide">
      <ProposalStatusTag status={decision} />
      <span className="muted">
        {approvals.settled(approvals.statuses[decision], decided_by)}. {approvals.cannotUndo}
      </span>
      {nextHref && (
        <Link className="button quiet" href={nextHref}>
          {approvals.next}
        </Link>
      )}
    </div>
  );
}
