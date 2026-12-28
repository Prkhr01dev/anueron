import type { Schemas } from "../../api/client.ts";
import type { Days } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { dayAfter } from "../../json.ts";

/** A round waits for calling hours, so its last call can be days after its first. */
const LONGEST = 7;

/** The days that hold the calls of a round: a week from its start, or until it was stopped. */
export function daysOfRound(
  { created_at, stopped_at }: Pick<Schemas["RunSummary"], "created_at" | "stopped_at">,
  today = todayInIndia(),
): Days {
  const first = todayInIndia(new Date(created_at));
  const ends = [today, dayAfter(first, LONGEST - 1)];
  if (stopped_at) ends.push(todayInIndia(new Date(stopped_at)));
  const last = ends.reduce((earliest, day) => (day < earliest ? day : earliest));
  return { first, last };
}
