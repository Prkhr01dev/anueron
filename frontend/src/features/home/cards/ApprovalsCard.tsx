import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../../api/client.ts";
import { Link } from "../../../app/router.tsx";
import { Button } from "../../../components/Button.tsx";
import { QueryView } from "../../../components/QueryView.tsx";
import { strings } from "../../../strings/index.ts";
import { BulkDecision } from "../../approvals/BulkDecision.tsx";
import { PROPOSALS_KEY } from "../../approvals/queries.ts";
import type { CardOf } from "../assistant.ts";
import { RequestList } from "../Requests.tsx";
import { CardFoot, CardFrame } from "./CardFrame.tsx";

const { cards } = strings.home;

const DECISIONS = { approve: "approved", decline: "declined" } as const;
const MOST = 100;

interface ApprovalsCardProps {
  card: CardOf<"approvals">;
  onDone: (text: string) => void;
}

/** The dialog reads every request again and leaves out those that were decided meanwhile. */
export function ApprovalsCard({ card, onDone }: ApprovalsCardProps) {
  const { proposal_ids: ids, decision } = card;
  const [isDeciding, setIsDeciding] = useState(false);
  const query = useQuery({
    queryKey: [...PROPOSALS_KEY, "still-open"],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals", { query: { is_open: true, limit: MOST }, signal }),
  });
  const open = query.data?.items.filter(({ id }) => ids.includes(id));
  // On a longer list, a request that is not on its first page may still wait.
  const isDecided = open?.length === 0 && query.data?.next_before === null;
  return (
    <>
      <CardFrame
        icon="approvals"
        title={card.title}
        done={isDecided && <strong>{cards.decided(ids.length)}</strong>}
      >
        <div className="tool-body">
          <QueryView query={query}>{() => <RequestList requests={open ?? []} />}</QueryView>
        </div>
        <CardFoot note={cards.readBefore}>
          <Link className="button quiet" href="/approvals">
            {cards.oneByOne}
          </Link>
          <Button look="dark" onClick={() => setIsDeciding(true)}>
            {cards[decision](open?.length || ids.length)}
          </Button>
        </CardFoot>
      </CardFrame>
      {isDeciding && (
        <BulkDecision
          decision={DECISIONS[decision]}
          ids={ids}
          onCancel={() => setIsDeciding(false)}
          onDone={() => {
            setIsDeciding(false);
            onDone(cards.decidedDone);
          }}
        />
      )}
    </>
  );
}
