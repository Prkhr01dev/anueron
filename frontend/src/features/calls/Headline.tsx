import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDateTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { proposalQuery } from "../approvals/queries.ts";
import { summaryOf } from "../approvals/summary.ts";
import { lengthOf } from "./callState.ts";
import { callerOf } from "./queries.ts";

const { headline } = strings.calls;

/** Who it was and what came of it, in one sentence. */
export function Headline({ call, isUnfinished }: HeadlineProps) {
  const { state, proposals, playbook } = call;
  const [first] = proposals;
  const when = formatDateTime(call.started_at ?? call.created_at);
  return (
    <header>
      <h2 className="sentence">
        <PlainText text={callerOf(call)} />
        {": "}
        {first ? (
          <Asked {...first} more={proposals.length - 1} />
        ) : isUnfinished ? (
          headline.unfinished
        ) : (
          headline.states[state]
        )}
      </h2>
      <p className="muted">{[playbook, when, lengthOf(call)].filter(Boolean).join(", ")}</p>
    </header>
  );
}

interface HeadlineProps {
  call: Schemas["CallDetail"];
  isUnfinished: boolean;
}

/** The request's own words once they are here, and its kind until then. */
function Asked({ id, action, status, more }: Schemas["CallProposal"] & { more: number }) {
  const { data } = useQuery(proposalQuery(id));
  return (
    <>
      <PlainText text={data ? summaryOf(data) : humanise(action)} />
      {more > 0 && headline.andMore(more)}. {headline.decisions[status]}
    </>
  );
}
