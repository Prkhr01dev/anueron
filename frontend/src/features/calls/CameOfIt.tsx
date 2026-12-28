import type { Schemas } from "../../api/client.ts";
import { Bones } from "../../components/Bones.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { summaryOf } from "../approvals/summary.ts";
import { CallStateTag } from "./CallStateTag.tsx";
import type { Became } from "./became.ts";

const { came } = strings;

type Request = Pick<Schemas["ProposalSummary"], "action" | "status">;

interface CameOfItProps {
  call: Pick<Schemas["CallSummary"], "state" | "manager_answered">;
  /** From `becameOf`. */
  became: Became;
}

/** What a call led to, in words. Nothing where only its state is known. */
export function CameOfIt({ call: { manager_answered }, became }: CameOfItProps) {
  switch (became.kind) {
    case "loading":
      return <Bones lines={1} />;
    case "none":
      return manager_answered === false ? came.wantedManager : came.none;
    case "request":
      return (
        <>
          <PlainText text={summaryOf(became.request)} />
          {became.more > 0 && ` ${came.andMore(became.more)}`}
        </>
      );
    default:
      return null;
  }
}

/** Where it stands now: at its request, or at the call itself while no request is known. */
export function CameOfItTag({ call: { state, manager_answered }, became }: CameOfItProps) {
  if (manager_answered === false) {
    return <Tag tone="attention" icon="calls" text={came.callBack} />;
  }
  if (became.kind === "request") return <RequestTag {...became.request} />;
  if (became.kind === "none" || became.kind === "loading") return null;
  return <CallStateTag state={state} />;
}

const TONES: Record<Request["status"], Tone> = {
  needs_review: "attention",
  ready: "info",
  approved: "good",
  declined: "neutral",
};

/** In a word or two, for a row. An approved order is more than approved: it was ordered. */
export function RequestTag({ action, status }: Request) {
  const isOrdered = status === "approved" && action === "create_order";
  return (
    <Tag
      tone={TONES[status]}
      text={isOrdered ? came.ordered : came.statuses[status]}
      {...(status === "declined" && { icon: "failed" })}
    />
  );
}
