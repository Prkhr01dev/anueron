import { useQuery } from "@tanstack/react-query";
import { api, urlOf } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { nameOf } from "../approvals/Inbox.tsx";
import { ProposalStatusTag } from "../approvals/ProposalStatusTag.tsx";
import { PROPOSALS_KEY } from "../approvals/queries.ts";
import { WaitingLine } from "./WaitingLine.tsx";

const { today } = strings;
const SHOWN = 4;

interface DecisionsProps {
  date: string;
  playbook: string;
  /** How many of this day's requests wait, from the summary. */
  total: number;
}

/** The newest requests that wait for a person. */
export function Decisions({ date, playbook, total }: DecisionsProps) {
  const filters = { date, playbook: playbook || null };
  const query = useQuery({
    queryKey: [...PROPOSALS_KEY, "newest", filters, total],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals", {
        query: { ...filters, is_open: true, limit: SHOWN },
        signal,
      }),
  });
  return (
    <Section
      title={today.waiting}
      aside={
        total > 0 && (
          <Link className="text-link" href={urlOf("/approvals", { query: filters })}>
            {today.seeAll(total)}
          </Link>
        )
      }
    >
      <QueryView query={query}>
        {({ items }) =>
          items.length === 0 ? (
            <p className="muted">{today.nothingWaiting}</p>
          ) : (
            <ul className="items">
              {items.map((request) => (
                <WaitingLine
                  key={request.id}
                  to={href("/approvals/:id", { id: request.id })}
                  name={nameOf(request)}
                  detail={request.summary ?? humanise(request.action)}
                  status={<ProposalStatusTag status={request.status} />}
                />
              ))}
            </ul>
          )
        }
      </QueryView>
    </Section>
  );
}
