import type { Schemas } from "../api/client.ts";

type Status = Schemas["NotificationStatus"];

const statuses: Record<Status, string> = {
  queued: "Waiting to be sent",
  preview: "Preview, not sent",
  sending: "Sending",
  sent: "Sent",
  delivered: "Delivered",
  failed: "Not delivered",
  unknown: "Not known if sent",
};

/** What the status alone does not say. */
const explanations: Partial<Record<Status, string>> = {
  preview:
    "WhatsApp is not connected for your business, so nobody received this. It is what would have been sent.",
  sent: "WhatsApp accepted it. Delivery is not confirmed yet.",
  unknown:
    "This may or may not have been sent. It will not be sent again. Someone should check with this person.",
};

/** The codes in `backend/app/notifications`. WhatsApp's own numbered codes are not listed. */
const reasons: Record<string, string> = {
  suppressed: "Contact with this person was stopped.",
  no_consent: "This person has not agreed to WhatsApp messages.",
  not_allowed: "Messages are not switched on for your business.",
  messages_off: "WhatsApp was disconnected before this could be sent.",
  worker_stopped: "Sending was interrupted.",
  whatsapp_timeout: "WhatsApp did not answer in time.",
  whatsapp_no_answer: "WhatsApp could not be reached.",
  whatsapp_bad_reply: "WhatsApp gave an answer that could not be read.",
  whatsapp_failed: "WhatsApp could not deliver it.",
};

const recipients: Record<Schemas["Recipient"], string> = { owner: "Owner", contact: "Contact" };

export const notifications = {
  title: "WhatsApp messages",
  empty: "Nobody was sent a message about this.",
  recipients,
  statuses,
  explanations,
  reasons,
  otherReason: (code: string) => `WhatsApp reported a problem. Code: ${code}`,
};
