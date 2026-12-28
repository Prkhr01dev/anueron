import type { Schemas } from "../../api/client.ts";
import type { Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const { contacts } = strings;

type Contact = Pick<Schemas["ContactSummary"], "consents" | "is_suppressed">;

/** Anybody else is left out of a call round, so they are never offered for one. */
export function mayBeCalled({ consents, is_suppressed }: Contact): boolean {
  return !is_suppressed && consents.includes("ai_call");
}

/** In their order, but whoever may not be called comes last. */
export function callableFirst<Person extends Contact>(people: readonly Person[]): Person[] {
  return people.toSorted((one, other) => Number(mayBeCalled(other)) - Number(mayBeCalled(one)));
}

/** What a person agreed to, in one line. */
export function consentOf(contact: Contact): { tone: Tone; text: string } {
  if (contact.is_suppressed) return { tone: "danger", text: contacts.suppressed };
  const toCalls = mayBeCalled(contact);
  const toWhatsApp = contact.consents.includes("whatsapp");
  if (toCalls) {
    return { tone: "good", text: toWhatsApp ? contacts.agreed.both : contacts.agreed.calls };
  }
  return { tone: "neutral", text: toWhatsApp ? contacts.agreed.whatsapp : contacts.agreed.none };
}
