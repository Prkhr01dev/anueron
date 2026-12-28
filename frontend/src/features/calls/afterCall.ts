import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";
import type { EndReason } from "./endReason.ts";

const { after, ends } = strings.calls.test;

/** Undefined while it loads, and null when it could not be loaded. */
export type PlanAfter = Schemas["PlanDetail"] | null | undefined;

interface AfterCall {
  sentence: string;
  note?: string;
  /** Where to go on. Nothing until the server has said whether another call is possible. */
  next: "another" | "plans" | null;
}

export function afterCall(end: EndReason, plan: PlanAfter): AfterCall {
  const sentence = ends[end];
  if (plan === undefined) return { sentence, next: null };
  const isAtLimit = end === "time_limit";
  if (plan?.kind === "free" && plan.is_free_call_used) {
    if (!isAtLimit && end !== "completed") return { sentence, next: "plans" };
    const why = isAtLimit ? `${after.freeLimit(plan.call_minutes)} ` : "";
    return { sentence: after.free, note: why + after.reading, next: "plans" };
  }
  if (plan?.kind === "full" && isAtLimit) {
    return { sentence: after.limit(plan.call_minutes), note: after.reading, next: "another" };
  }
  return { sentence, next: "another" };
}
