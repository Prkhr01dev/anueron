import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

interface Answer<Data> {
  data: Data | undefined;
  error: Error | null;
}

export type PlanState = "loading" | "failed" | "unused" | "used" | "full";

/** Only an answer from the server can say that the free calls are used. */
export function planStateOf({ data, error }: Answer<Schemas["PlanDetail"]>): PlanState {
  if (!data) return error ? "failed" : "loading";
  if (data.kind === "full") return "full";
  return data.free_calls_left === 0 ? "used" : "unused";
}

/** What a free account is told in place of a cost, because it pays nothing. Null for any other. */
export function freeNoteOf(plan: Schemas["PlanDetail"] | undefined): string | null {
  if (plan?.kind !== "free") return null;
  const { callUsed, callsLeft, whenUsed } = strings.plan;
  const left = plan.free_calls_left ?? 0;
  return left ? `${callsLeft(left, plan.call_minutes)}. ${whenUsed}` : callUsed;
}

/** Undefined while it loads, and null when there is no address to show. */
export function addressOf({ data, error }: Answer<Schemas["Contact"]>): string | null | undefined {
  if (data) return data.email;
  return error ? null : undefined;
}

export function mailtoFor(email: string): string {
  return `mailto:${email}?subject=${encodeURIComponent(strings.plan.contact.subject)}`;
}
