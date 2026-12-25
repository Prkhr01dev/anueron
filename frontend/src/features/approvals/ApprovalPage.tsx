import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Facts } from "../../components/Facts.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { formatDateTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CapturedValues } from "../evidence/CapturedValues.tsx";
import { NotificationList } from "../notifications/NotificationList.tsx";
import { EditHistory } from "./EditHistory.tsx";
import { Effect } from "./Effect.tsx";
import { ProposalActions } from "./ProposalActions.tsx";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";
import { DECISION_ID, payloadOf, proposalQuery } from "./queries.ts";

const { approvals } = strings;

export function ApprovalPage({ id }: { id: string }) {
  const query = useQuery(proposalQuery(id));
  return <QueryView query={query}>{(proposal) => <Approval proposal={proposal} />}</QueryView>;
}

function Approval({ proposal }: { proposal: Schemas["ProposalDetail"] }) {
  const {
    action,
    call_id,
    contact_name,
    created_at,
    decision,
    edits,
    notifications,
    status,
    values,
    version,
  } = proposal;
  return (
    <Page
      title={humanise(action)}
      intro={`${contact_name ?? approvals.unknownContact} · ${formatDateTime(created_at)}`}
      back={{ href: "/approvals", label: approvals.title }}
      aside={<ProposalStatusTag status={status} />}
    >
      {decision && <Decision decision={decision} />}
      <Section title={approvals.details}>
        <JsonView value={payloadOf(proposal)} />
        <p className="muted">
          {approvals.versionShown(version)} ·{" "}
          <Link className="text-link" href={href("/calls/:id", { id: call_id })}>
            {approvals.openCall}
          </Link>
        </p>
      </Section>
      {!decision && (
        <Section title={approvals.effect}>
          <Effect proposal={proposal} />
          <ProposalActions proposal={proposal} />
        </Section>
      )}
      {decision?.decision === "approved" && (
        <Section title={strings.notifications.title}>
          <NotificationList notifications={notifications} />
        </Section>
      )}
      <Section title={approvals.values}>
        <CapturedValues callId={call_id} values={values} />
      </Section>
      {edits.length > 0 && (
        <Section title={approvals.history}>
          <EditHistory edits={edits} />
        </Section>
      )}
    </Page>
  );
}

function Decision({ decision }: { decision: Schemas["DecisionDetail"] }) {
  return (
    <Section title={approvals.decision} headingId={DECISION_ID}>
      <Facts
        facts={{
          [approvals.decision]: approvals.statuses[decision.decision],
          [approvals.versionLabel]: decision.proposal_version,
          [approvals.decidedBy]: decision.decided_by,
          [approvals.decidedAt]: formatDateTime(decision.created_at),
          [approvals.reason]: decision.reason,
        }}
      />
    </Section>
  );
}
