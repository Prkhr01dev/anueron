import type { Schemas } from "../../api/client.ts";
import { formatShortDay, todayInIndia } from "../../format.ts";
import { dayAfter } from "../../json.ts";
import { strings } from "../../strings/index.ts";

type Row = Pick<Schemas["ProposalSummary"], "call_started_at" | "created_at">;

export interface DayOf<R> {
  day: string;
  rows: R[];
}

/** When the call was. A request without a time of its own call has only its own. */
export function timeOf({ call_started_at, created_at }: Row): string {
  return call_started_at ?? created_at;
}

/** Neighbours from the same day in India, in the order that they came in. */
export function byDay<R extends Row>(rows: readonly R[]): DayOf<R>[] {
  const days: DayOf<R>[] = [];
  for (const row of rows) {
    const day = todayInIndia(new Date(timeOf(row)));
    const last = days.at(-1);
    if (last?.day === day) last.rows.push(row);
    else days.push({ day, rows: [row] });
  }
  return days;
}

/** The heading over a day's rows: "Today", "Yesterday" or "24 Dec". */
export function dayName(day: string, today = todayInIndia()): string {
  if (day === today) return strings.approvals.today;
  return day === dayAfter(today, -1) ? strings.approvals.yesterday : formatShortDay(day);
}
