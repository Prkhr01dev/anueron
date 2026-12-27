import type { Schemas } from "../../api/client.ts";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { contacts } = strings;

interface ConsentProps {
  contact: Schemas["ContactSummary"];
  purpose: Schemas["ConsentPurpose"];
  /** The words stand beside it already. */
  isNamed?: boolean;
}

/** Whether this person agreed to one kind of contact. */
export function Consent({ contact, purpose, isNamed = false }: ConsentProps) {
  const agreed = contact.consents.includes(purpose);
  return (
    <span className="tags">
      {/* On phones there is no column heading to say what this is about. */}
      {!isNamed && <span className="phone-only">{contacts.consents[purpose]}</span>}
      {contact.is_suppressed ? (
        <Tag tone="danger" text={contacts.stopped} />
      ) : (
        <Tag text={agreed ? contacts.yes : contacts.no} {...(agreed && { icon: "check" })} />
      )}
    </span>
  );
}
