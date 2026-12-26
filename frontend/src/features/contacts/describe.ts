import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

/** Two contacts can share a name, so the digits always go with it. */
export function describe({
  name,
  phone_last4,
}: Pick<Schemas["ContactSummary"], "name" | "phone_last4">): string {
  const phone = strings.contacts.phone(phone_last4);
  return name ? `${name} (${phone})` : phone;
}
