import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";
import { summaryOf } from "../approvals/summary.ts";

const { alerts } = strings;
type Request = Pick<Schemas["ProposalSummary"], "action" | "contact_name" | "status" | "summary">;

/** What comes after the name: " wants 20 …" for an order that is clear enough to name. */
export function whatOf(request: Pick<Request, "action" | "summary">): string {
  const isOrder = request.action === "create_order" && request.summary !== null;
  return (isOrder ? alerts.wants : ": ") + summaryOf(request);
}

/** Whether part of what was heard is still in doubt, even if it can be written in one line. */
export function needsChecking({ status, summary }: Pick<Request, "status" | "summary">): boolean {
  return status === "needs_review" || summary === null;
}

/** One line for everything that came at once. */
export function arrivalText(arrived: readonly Request[], isMore: boolean): string {
  const [first, ...others] = arrived;
  if (!first || others.length > 0) return alerts.arrived(arrived.length, isMore);
  const text = first.contact_name + whatOf(first);
  return needsChecking(first) ? `${text}. ${alerts.needsChecking}` : text;
}
