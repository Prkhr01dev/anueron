import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

type Named = Pick<Schemas["ContactSummary"], "name" | "phone_last4">;

/** A name, or the same words as the server has for somebody without one. */
export function nameOf({ name, phone_last4 }: Named): string {
  return name ?? strings.contacts.phone(phone_last4);
}

/** Two contacts can share a name, so the digits always go with it. */
export function describe({ name, phone_last4 }: Named): string {
  const phone = strings.contacts.phone(phone_last4);
  return name ? `${name} (${phone})` : phone;
}
