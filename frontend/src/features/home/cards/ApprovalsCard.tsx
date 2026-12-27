import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "../../../app/router.tsx";
import { Button } from "../../../components/Button.tsx";
import { QueryView } from "../../../components/QueryView.tsx";
import { strings } from "../../../strings/index.ts";
import { BulkDecision } from "../../approvals/BulkDecision.tsx";
import { isOpen, requestsQuery } from "../../approvals/queries.ts";
import type { CardOf } from "../assistant.ts";
import { RequestList } from "../Requests.tsx";
import { CardFoot, CardFrame } from "./CardFrame.tsx";

const { cards } = strings.home;

const DECISIONS = { approve: "approved", decline: "declined" } as const;

interface ApprovalsCardProps {
  card: CardOf<"approvals">;
  onDone: (text: string) => void;
}

/** The dialog reads every request again and leaves out those that were decided meanwhile. */
export function ApprovalsCard({ card, onDone }: ApprovalsCardProps) {
  const { proposal_ids: ids, decision } = card;
  // Kept while the dialog is open: what it decides must not change underneath.
  const [deciding, setDeciding] = useState<readonly string[] | null>(null);
  const query = useQuery(requestsQuery(ids));
  // The rows, the number on the button and what it acts on are all of these, and nothing else.
  const open = query.data?.filter(isOpen);
  const found = query.data?.length ?? 0;
  return (
    <>
      <CardFrame
        icon="approvals"
        title={card.title}
        done={found > 0 && open?.length === 0 && <strong>{cards.decided(found)}</strong>}
        over={query.data && found === 0 ? cards.requestsGone : undefined}
      >
        <div className="tool-body">
          <QueryView query={query}>
            {(requests) => <RequestList requests={requests.filter(isOpen)} />}
          </QueryView>
        </div>
        <CardFoot note={cards.readBefore}>
          <Link className="button quiet" href="/approvals">
            {cards.oneByOne}
          </Link>
          {open && (
            <Button look="dark" onClick={() => setDeciding(open.map(({ id }) => id))}>
              {cards[decision](open.length)}
            </Button>
          )}
        </CardFoot>
      </CardFrame>
      {deciding && (
        <BulkDecision
          decision={DECISIONS[decision]}
          ids={deciding}
          onCancel={() => setDeciding(null)}
          onDone={() => {
            setDeciding(null);
            onDone(cards.decidedDone);
          }}
        />
      )}
    </>
  );
}
