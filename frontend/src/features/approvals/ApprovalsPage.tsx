import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { Page } from "../../components/Page.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { StatusFilter } from "../../components/StatusFilter.tsx";
import { formatDateTime, humanise } from "../../format.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";
import { PROPOSALS_KEY } from "./queries.ts";

const { approvals } = strings;

export function ApprovalsPage() {
  const [filter, setFilter] = useSearchParam("status");
  const status = knownKey(approvals.statuses, filter);
  return (
    <Page title={approvals.title} intro={approvals.intro}>
      <StatusFilter
        label={approvals.statusFilter}
        names={approvals.statuses}
        value={status ?? ""}
        onChange={setFilter}
      />
      <PagedList
        label={approvals.title}
        empty={status ? approvals.emptyFiltered : approvals.empty}
        queryKey={[...PROPOSALS_KEY, "list", status]}
        load={(cursor, signal) =>
          api("get", "/api/v1/proposals", { query: { ...cursor, status }, signal })
        }
      >
        {(proposal) => <ProposalRow {...proposal} />}
      </PagedList>
    </Page>
  );
}

function ProposalRow({ id, action, contact_name, created_at, status }: Schemas["ProposalSummary"]) {
  return (
    <Link className="list-row" href={href("/approvals/:id", { id })}>
      <span className="list-main">
        <strong>{humanise(action)}</strong>
        <span className="muted">
          {contact_name ?? approvals.unknownContact} · {formatDateTime(created_at)}
        </span>
      </span>
      <ProposalStatusTag status={status} />
    </Link>
  );
}
