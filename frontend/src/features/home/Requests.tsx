import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { strings } from "../../strings/index.ts";
import { proposalQuery } from "../approvals/queries.ts";
import { summaryOf } from "../approvals/summary.ts";
import { ClipButton } from "../evidence/ClipButton.tsx";

type Request = Schemas["ProposalSummary"];

/** Requests in two lines each, with the caller's own voice where a value was heard. */
export function RequestList({ requests }: { requests: readonly Request[] }) {
  return (
    <ul className="request-list">
      {requests.map((request) => {
        const name = request.contact_name ?? strings.home.now.unknownCaller;
        return (
          <li key={request.id}>
            <Voice id={request.id} name={name} />
            <Link href={href("/approvals/:id", { id: request.id })}>
              <strong className="cut">
                <PlainText text={name} />
              </strong>
              <span className="muted cut">{summaryOf(request)}</span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

/** The list does not say which value has a clip, so each request is read for it. */
function Voice({ id, name }: { id: string; name: string }) {
  const { data } = useQuery(proposalQuery(id));
  const heard = data?.values.find(({ quotes }) => quotes.length > 0);
  return heard ? <ClipButton valueId={heard.id} name={name} /> : <span />;
}
