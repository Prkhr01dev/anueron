import type { Schemas } from "../../api/client.ts";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

type Status = Schemas["NotificationStatus"];

const TONES: Record<Status, Tone> = {
  queued: "neutral",
  preview: "attention",
  sending: "info",
  sent: "info",
  delivered: "good",
  failed: "danger",
  unknown: "danger",
};

export function MessageStatusTag({ status }: { status: Status }) {
  return (
    <Tag
      tone={TONES[status]}
      text={strings.notifications.statuses[status]}
      {...(status === "sent" && { icon: "check" })}
    />
  );
}
