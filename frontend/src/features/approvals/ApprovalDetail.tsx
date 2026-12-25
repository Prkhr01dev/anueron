import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { announce } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { cameFromLink, Link } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Facts } from "../../components/Facts.tsx";
import { Icon } from "../../components/Icon.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { CardPart } from "../../components/Section.tsx";
import { formatDateTime, formatDayTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Evidence } from "../evidence/CapturedValues.tsx";
import { NotificationList } from "../notifications/NotificationList.tsx";
import { EditHistory } from "./EditHistory.tsx";
import { Effects, Warnings } from "./Effect.tsx";
import { nameOf } from "./Inbox.tsx";
import { ProposalActions } from "./ProposalActions.tsx";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";
import { DECISION_ID, payloadOf, proposalQuery } from "./queries.ts";

const { approvals } = strings;

interface ApprovalDetailProps {
  id: string;
  /** Back to the list, on phones. */
  listHref: string;
  /** Another request that waits, for when this one is decided. */
  nextId: string | undefined;
  search: string;
}

export function ApprovalDetail({ id, listHref, nextId, search }: ApprovalDetailProps) {
  const query = useQuery(proposalQuery(id));
  return (
    <>
      <Link className="back phone-only" href={listHref}>
        <Icon name="left" />
        {approvals.allRequests}
      </Link>
      <QueryView query={query}>
        {(proposal) => (
          <Approval
            proposal={proposal}
            nextHref={nextId && href("/approvals/:id", { id: nextId }) + search}
          />
        )}
      </QueryView>
    </>
  );
}

interface ApprovalProps {
  proposal: Schemas["ProposalDetail"];
  nextHref: string | undefined;
}

function Approval({ proposal, nextHref }: ApprovalProps) {
  const { action, call_id, decision, edits, notifications, playbook, status, values, version } =
    proposal;
  const title = approvals.titleOf(humanise(action), nameOf(proposal));
  const heading = useHeading(title);
  return (
    <article className="card" aria-labelledby="request-title">
      <header className="detail-head">
        <div className="item-main">
          <h2 ref={heading} id="request-title" tabIndex={-1}>
            {title}
          </h2>
          <p className="muted">
            {playbook}, {formatDayTime(proposal.call_started_at ?? proposal.created_at)}.{" "}
            <Link className="text-link" href={href("/calls/:id", { id: call_id })}>
              {approvals.openCall}
            </Link>
          </p>
        </div>
        <ProposalStatusTag status={status} />
      </header>
      {!decision && <Warnings proposal={proposal} />}
      {decision && <Decision decision={decision} />}
      <CardPart title={approvals.details[decision?.decision ?? "open"]}>
        <JsonView value={payloadOf(proposal)} />
        <p className="muted small">{approvals.versionShown(version)}</p>
      </CardPart>
      <CardPart title={approvals.values}>
        <Evidence callId={call_id} values={values} />
      </CardPart>
      {!decision && (
        <CardPart title={approvals.effect}>
          <Effects proposal={proposal} />
        </CardPart>
      )}
      {decision?.decision === "approved" && (
        <CardPart title={strings.notifications.title}>
          <NotificationList notifications={notifications} />
        </CardPart>
      )}
      {edits.length > 0 && (
        <CardPart title={approvals.history}>
          <EditHistory edits={edits} />
        </CardPart>
      )}
      {!decision && <ProposalActions proposal={proposal} />}
      {decision && nextHref && (
        <div className="card-actions">
          <Link className="button quiet" href={nextHref}>
            {approvals.next}
          </Link>
        </div>
      )}
    </article>
  );
}

/** A phone shows only the request, so it takes the focus. Beside the list it is read out. */
function useHeading(title: string) {
  const heading = useRef<HTMLHeadingElement>(null);
  const isPhone = useIsPhone();
  const atOpening = useRef({ title, isPhone });
  useEffect(() => {
    if (!cameFromLink()) return;
    if (atOpening.current.isPhone) {
      window.scrollTo(0, 0);
      heading.current?.focus({ preventScroll: true });
    } else {
      announce(atOpening.current.title);
    }
  }, []);
  return heading;
}

function Decision({ decision }: { decision: Schemas["DecisionDetail"] }) {
  return (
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
  );
}
