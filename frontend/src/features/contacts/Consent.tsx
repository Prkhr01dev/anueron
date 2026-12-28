import type { Schemas } from "../../api/client.ts";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { contacts } = strings;

interface ConsentProps {
  contact: Schemas["ContactSummary"];
  purpose: Schemas["ConsentPurpose"];
}

/** Whether this person agreed to one kind of contact. The words for the kind stand beside it. */
export function Consent({ contact, purpose }: ConsentProps) {
  if (contact.is_suppressed) return <Tag tone="danger" text={contacts.stopped} />;
  return contact.consents.includes(purpose) ? (
    <Tag tone="good" text={contacts.agreedTo} />
  ) : (
    <Tag text={contacts.notAgreed} />
  );
}
