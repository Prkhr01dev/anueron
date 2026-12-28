import type { Schemas } from "../../api/client.ts";
import { groupByDay, type DayOf } from "../../components/period.ts";

export { dayName, type DayOf } from "../../components/period.ts";

type Row = Pick<Schemas["ProposalSummary"], "call_started_at" | "created_at">;

/** When the call was. A request without a time of its own call has only its own. */
export function timeOf({ call_started_at, created_at }: Row): string {
  return call_started_at ?? created_at;
}

export function byDay<R extends Row>(rows: readonly R[]): DayOf<R>[] {
  return groupByDay(rows, timeOf);
}
