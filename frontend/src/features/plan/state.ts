import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

interface Answer<Data> {
  data: Data | undefined;
  error: Error | null;
}

export type PlanState = "loading" | "failed" | "unused" | "used" | "full";

/** Only an answer from the server can say that the free call is used. */
export function planStateOf({ data, error }: Answer<Schemas["PlanDetail"]>): PlanState {
  if (!data) return error ? "failed" : "loading";
  if (data.kind === "full") return "full";
  return data.is_free_call_used ? "used" : "unused";
}

/** Undefined while it loads, and null when there is no address to show. */
export function addressOf({ data, error }: Answer<Schemas["Contact"]>): string | null | undefined {
  if (data) return data.email;
  return error ? null : undefined;
}

export function mailtoFor(email: string): string {
  return `mailto:${email}?subject=${encodeURIComponent(strings.plan.contact.subject)}`;
}
