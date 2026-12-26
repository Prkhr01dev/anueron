import type { Schemas } from "../../api/client.ts";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

type Status = Schemas["ProposalStatus"];

const TONES: Record<Status, Tone> = {
  needs_review: "attention",
  ready: "info",
  approved: "good",
  declined: "neutral",
};

export function ProposalStatusTag({ status }: { status: Status }) {
  return (
    <Tag
      tone={TONES[status]}
      text={strings.approvals.statuses[status]}
      {...(status === "declined" && { icon: "failed" })}
    />
  );
}
