import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { proposalQuery } from "../approvals/queries.ts";
import { CapturedValues } from "../evidence/CapturedValues.tsx";
import { NotificationList } from "../notifications/NotificationList.tsx";

const { orders } = strings;

/** One order: what was approved, who was told, and the words behind it. */
export function OrderDetails({ order }: { order: Schemas["OrderDetail"] }) {
  const { created_at, lines, proposal_id, notifications } = order;
  const proposal = useQuery(proposalQuery(proposal_id));
  const approver = proposal.data?.decision?.decided_by;
  return (
    <div className="details">
      <dl className="lines">
        {lines.map(({ product_id, product_name, quantity, unit }) => (
          <div key={product_id}>
            <dt>{product_name}</dt>
            <dd>
              <strong>{orders.quantity(quantity, unit)}</strong>
            </dd>
          </div>
        ))}
        <div>
          <dt className="muted">{orders.approvedAt}</dt>
          <dd>{formatDateTime(created_at)}</dd>
        </div>
        {approver && (
          <div>
            <dt className="muted">{orders.approvedBy}</dt>
            <dd>{approver}</dd>
          </div>
        )}
      </dl>
      <section>
        <h3>{strings.notifications.title}</h3>
        <NotificationList notifications={notifications} />
      </section>
      <section>
        <h3>{orders.proof}</h3>
        <QueryView query={proposal}>
          {({ call_id, values }) => <CapturedValues callId={call_id} values={values} />}
        </QueryView>
      </section>
      <div className="actions">
        <Link className="button quiet" href={href("/approvals/:id", { id: proposal_id })}>
          {orders.approval}
        </Link>
        {proposal.data && (
          <Link className="button quiet" href={href("/calls/:id", { id: proposal.data.call_id })}>
            {orders.call}
          </Link>
        )}
      </div>
    </div>
  );
}
