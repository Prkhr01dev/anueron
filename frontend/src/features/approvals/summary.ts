import type { Schemas } from "../../api/client.ts";
import { formatShortDay, humanise } from "../../format.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";

const { approvals } = strings;
/** The server writes these two as "Soap bar 4 piece, Dish liquid +2 bottle". */
const WITH_AMOUNTS = new Set(["create_order", "adjust_stock"]);

/** What a request asks for, in a line of a list. */
export function summaryOf({
  action,
  summary,
}: Pick<Schemas["ProposalSummary"], "action" | "summary">): string {
  if (summary === null) {
    return action === "create_order"
      ? approvals.orderUnclear
      : approvals.notComplete(humanise(action));
  }
  if (action === "request_callback") {
    // Written as 28-12-2026.
    const [day, month, year] = summary.split("-");
    return year ? approvals.callBackOn(formatShortDay(`${year}-${month}-${day}`)) : summary;
  }
  if (!WITH_AMOUNTS.has(action)) return summary;
  return summary.replace(
    /(\d+) (\p{L}+)(?=, |$)/gu,
    (_, amount: string, unit: string) => `${amount} ${unitOf(Number(amount), unit)}`,
  );
}
