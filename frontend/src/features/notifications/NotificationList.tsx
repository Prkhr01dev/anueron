import type { Schemas } from "../../api/client.ts";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { explainReason } from "./reason.ts";

type Notification = Schemas["NotificationDetail"];

const text = strings.notifications;

const TONES: Record<Notification["status"], Tone> = {
  queued: "info",
  preview: "attention",
  sending: "info",
  sent: "info",
  delivered: "neutral",
  failed: "danger",
  unknown: "danger",
};

/** Who was told about an approval, and whether it reached them. Place it inside a Section. */
export function NotificationList({ notifications }: { notifications: readonly Notification[] }) {
  if (notifications.length === 0) return <EmptyState text={text.empty} />;
  return (
    <ul className="rows">
      {notifications.map((notification) => (
        <NotificationRow key={notification.id} {...notification} />
      ))}
    </ul>
  );
}

function NotificationRow(notification: Notification) {
  const { recipient, recipient_name, status, reason, created_at } = notification;
  const role = text.recipients[recipient];
  const explanation = text.explanations[status];
  return (
    <li>
      <div className="split">
        <span className="list-main">
          <strong>{recipient_name ?? role}</strong>
          <span className="muted">
            {role} · {formatDateTime(created_at)}
          </span>
        </span>
        <Tag tone={TONES[status]} text={text.statuses[status]} />
      </div>
      {reason && <p>{explainReason(reason)}</p>}
      {explanation && <p>{explanation}</p>}
      <blockquote>{notification.text}</blockquote>
    </li>
  );
}
