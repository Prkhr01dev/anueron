import type { Schemas } from "../../api/client.ts";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { contacts } = strings;

export function Permissions({ consents, is_suppressed }: Schemas["ContactSummary"]) {
  if (is_suppressed) return <Tag tone="danger" text={contacts.suppressed} />;
  if (consents.length === 0) return <Tag text={contacts.noConsent} />;
  return (
    <span className="tags">
      {consents.map((purpose) => (
        <Tag key={purpose} icon="check" text={contacts.consents[purpose]} />
      ))}
    </span>
  );
}
