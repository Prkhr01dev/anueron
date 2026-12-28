import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { strings } from "../../strings/index.ts";
import { orderOfQuery } from "../orders/queries.ts";
import { canApprove, mayDecide, shortText } from "./bulk.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";

const { approvals } = strings;

export type StepKind = "approve" | "edit" | "decline";

interface DecisionBarProps {
  proposal: Schemas["ProposalDetail"];
  /** It could not be brought up to date, so nobody may approve it. */
  isOld: boolean;
  onStart: (kind: StepKind) => void;
}

/** What can be done with an open request. Each button begins a step, and nothing is sent yet. */
export function DecisionBar({ proposal, isOld, onStart }: DecisionBarProps) {
  const { role } = useUser();
  const canDecide = mayDecide(role, proposal);
  const needsReview = proposal.status === "needs_review";
  const short = needsReview ? null : shortText(proposal);
  return (
    <div className="decide">
      {canApprove(role, proposal, isOld) && (
        <Button look="dark" onClick={() => onStart("approve")}>
          {approvals.approve}
          <kbd aria-hidden="true">A</kbd>
        </Button>
      )}
      <Button look={needsReview || short ? "dark" : "quiet"} onClick={() => onStart("edit")}>
        {needsReview ? approvals.fix : short ? approvals.changeAmount : approvals.edit}
        <kbd aria-hidden="true">E</kbd>
      </Button>
      {canDecide && (
        <Button onClick={() => onStart("decline")}>
          {approvals.decline}
          <kbd aria-hidden="true">D</kbd>
        </Button>
      )}
      {canDecide && short && (
        <p className="muted" role="status">
          {approvals.short.blocked(short)}
        </p>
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
  proposalId: string;
  decision: Schemas["DecisionDetail"];
  nextHref: string | undefined;
}

export function SettledBar({ proposalId, decision, nextHref }: SettledBarProps) {
  const { decision: outcome, decided_by } = decision;
  const { data: order } = useQuery({
    ...orderOfQuery(proposalId),
    enabled: outcome === "approved",
  });
  return (
    <div className="decide">
      <ProposalStatusTag status={outcome} />
      <span className="muted">
        {approvals.settled(approvals.statuses[outcome], decided_by)}. {approvals.cannotUndo}
      </span>
      {order && (
        <Link className="button dark" href={href("/orders/:id", { id: order.id })}>
          {strings.orders.view}
        </Link>
      )}
      {nextHref && (
        <Link className="button quiet" href={nextHref}>
          {approvals.next}
        </Link>
      )}
    </div>
  );
}
